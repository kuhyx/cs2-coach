/// The app's one source of truth: the coach's state, kept fresh.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:cs2_coach/data/changes.dart';
import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/data/health.dart';
import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/overview.dart';
import 'package:cs2_coach/data/replay.dart';
import 'package:cs2_coach/data/round_review.dart';
import 'package:cs2_coach/data/rung_ask.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/offline/disk.dart';
import 'package:cs2_coach/offline/outbox.dart';
import 'package:cs2_coach/offline/phone_read.dart';
import 'package:cs2_coach/offline/sync.dart';
import 'package:cs2_coach/phone/phone_store.dart';
import 'package:cs2_coach/services/connection.dart';
import 'package:material_ui/material_ui.dart';

/// Loads /api/app/state, polls it (every few seconds while a drill runs),
/// posts kuhy's actions and caches the heavy match data.
class CoachStore extends ChangeNotifier {
  /// A store over [api]; it polls every [busy] while a drill runs, else
  /// every [idle].
  new(
    this.api, {
    this.idle = const Duration(seconds: 30),
    this.busy = const Duration(seconds: 2),
    this.lost = const Duration(seconds: 5),
    this.disk,
  }) : outbox = disk == null ? null : Outbox(disk);

  /// The phone's own copy of what the coach sent, null where the app keeps
  /// none (tests).
  final OfflineDisk? disk;

  /// What waits for the coach to be reachable, null with no [disk].
  final Outbox? outbox;

  /// Fetches the videos and map data for the phone after each good load.
  OfflineSync? sync;

  /// When the coach last answered, null when it never did.
  DateTime? lastSync;

  /// The coach.
  final CoachApi api;

  /// The poll interval with no drill running.
  final Duration idle;

  /// The poll interval while a drill runs.
  final Duration busy;

  /// The poll interval on screen while the coach does not answer.
  final Duration lost;

  /// The last state, null before the first load.
  CoachState? state;

  late final PhoneReads? _phone = switch (outbox) {
    null => null,
    final box => PhoneReads(box),
  };

  /// His round reviews: the coach's, then the waiting ones the phone reads.
  List<RoundReview> get roundReviews {
    final kept = state?.roundReviews ?? const <RoundReview>[];
    return _phone?.overlay(kept) ?? kept;
  }

  /// Each drill's changes since he last played it, to rate (by drill id).
  Map<String, DrillChanges> changes = const {};

  /// The spray rung asked after a verified session saved none, null if none.
  RungAsk? rungAsk;

  /// Why the last load failed, null when it worked.
  String? error;

  /// The last load's HTTP status when it failed (0: not reachable).
  int? errorStatus;

  /// Whether the coach wants a token the app lacks or has wrong.
  bool get needsToken => api.config.token.isEmpty || errorStatus == 403;

  /// The coach's Steam token: ok, missing or expired; null when unknown.
  String? steamToken;

  /// The coach's last health, null when unknown.
  Health? coachHealth;

  /// The phone drills' seconds today.
  late final phoneDay = PhoneDay(disk);

  /// The phone lineups' boxes.
  late final phoneCards = PhoneCards(disk);

  Timer? _timer;
  bool _disposed = false;
  AppLifecycleListener? _screen;
  bool _onScreen = true;

  /// Whether the app is seen. Off screen the coach is asked nothing, unless an
  /// action still waits to be sent: the polls kept the phone's radio on (19 of
  /// the app's 23 mAh in 4 h, 2026-12-29). Back on screen it asks at once.
  bool get onScreen => _onScreen;
  set onScreen(bool seen) {
    if (seen == _onScreen) return;
    _onScreen = seen;
    if (!seen) _hides++;
    if (seen) {
      // what failed before he looked is no news: this load tells
      if (errorStatus == 0) {
        error = errorStatus = null;
        notifyListeners();
      }
      unawaited(refresh());
    } else if (pending == 0) {
      _timer?.cancel();
    }
  }

  /// How often the app left the screen: Android cuts a load it was in, which
  /// says nothing about the coach (kuhy, 2026-12-29: "coach not reachable",
  /// with the coach up).
  int _hides = 0;

  /// Keeps [onScreen] as the system says (the phone only: a desktop window
  /// costs no battery).
  void followScreen() => _screen ??= AppLifecycleListener(
    onHide: () => onScreen = false,
    onShow: () => onScreen = true,
  );
  final _overviews = <String, Future<Map<String, Overview>>>{};
  final _replays = <String, Future<Replay>>{};
  final _images = <String, Future<Uint8List>>{};

  /// How many of his actions wait for the coach.
  int get pending => outbox?.length ?? 0;

  /// Shows the state the phone kept, before the coach answers (the app opens
  /// with the PC off or in airplane mode). Nothing runs on the PC any more
  /// than the last time it answered, so no drill is shown as running.
  void restore() {
    final text = disk?.readText(_stateFile);
    if (text == null) return;
    _apply(CoachApi.decodeObject(text)..['active'] = null);
    _saved = text;
    final at = disk?.readText(_syncFile);
    lastSync = at == null ? null : DateTime.tryParse(at);
  }

  void _apply(Map<String, dynamic> raw) {
    state = CoachState.fromJson(raw);
    changes = parseChanges(raw['changes']);
    rungAsk = RungAsk.parse(raw['rung_ask']);
  }

  static const _stateFile = 'state.json';
  static const _syncFile = 'synced.txt';
  String? _saved;

  /// Loads the state now and keeps polling.
  Future<void> refresh() async {
    _timer?.cancel();
    final hides = _hides;
    try {
      var raw = await api.getJson('/api/app/state');
      if (await _flush()) raw = await api.getJson('/api/app/state');
      _apply(raw);
      _keep(raw);
      error = null;
      errorStatus = null;
    } on CoachApiException catch (e) {
      if (hides == _hides || e.status != 0) {
        error = '$e';
        errorStatus = e.status;
        if (undelivered(e)) _rejoinPhone();
      }
    }
    try {
      final h = await health();
      steamToken = str(obj(h['steam'])['token']);
      coachHealth = Health.fromJson(h);
    } on CoachApiException {
      steamToken = null;
      coachHealth = null;
    }
    if (_disposed) return;
    notifyListeners();
    final recording = state?.matches.any((m) => m.recordingClips) ?? false;
    _timer?.cancel(); // two loads at once leave one timer
    if (_onScreen || pending > 0) {
      final wait = _onScreen && errorStatus == 0
          ? lost
          : state?.active == null && !recording
          ? idle
          : busy;
      _timer = Timer(wait, refresh);
    }
    if (error == null) unawaited(sync?.run());
  }

  /// Sends what waited for the coach; whether anything went.
  Future<bool> _flush() async => (await outbox?.flush(api) ?? 0) > 0;

  /// Keeps the state as the coach sent it, when it differs from the copy.
  void _keep(Map<String, dynamic> raw) {
    lastSync = DateTime.now();
    disk?.writeText(_syncFile, lastSync!.toIso8601String());
    final text = jsonEncode(raw);
    if (text == _saved) return;
    _saved = text;
    disk?.writeText(_stateFile, text);
  }

  /// Points the app at [config], keeps it and loads from there.
  Future<void> connect(CoachConfig config) async {
    api.config = config;
    _overviews.clear();
    _replays.clear();
    _images.clear();
    await saveConfig(config);
    await refresh();
  }

  /// The coach's health (/api/health): CS2, services, demos, lock releases,
  /// the Steam login.
  Future<Map<String, dynamic>> health() => api.getJson('/api/health');

  /// Posts [action] with [body], then reloads; a failure is rethrown. A review,
  /// a suggestion or a rating that the coach cannot be reached for is kept on
  /// the phone and sent when it is back: a [QueuedAction] says so.
  Future<void> act(String action, Map<String, Object?> body) async {
    final box = outbox;
    final sent = box?.stamped(action, body) ?? body;
    try {
      await api.post(action, sent);
    } on CoachApiException catch (e) {
      if (box == null || !queued.contains(action) || !undelivered(e)) rethrow;
      box.add(action, sent);
      if (e is CoachUnreached && action == 'review') {
        unawaited(_readOnPhone(sent));
      }
      notifyListeners();
      throw const QueuedAction();
    }
    await refresh();
  }

  /// Joins the questions the phone got before the app was closed.
  void _rejoinPhone() {
    for (final body in _phone?.unheard() ?? const <Map<String, dynamic>>[]) {
      unawaited(_readOnPhone(body));
    }
  }

  /// Has the phone read the waiting review [body], then sends it if it can.
  Future<void> _readOnPhone(Map<String, Object?> body) async {
    final read = await _phone!.read(body, state, () {
      if (!_disposed) notifyListeners();
    });
    if (read && !_disposed) await refresh();
  }

  /// Keeps [action] on the phone, to go when the coach is back.
  void queue(String action, Map<String, Object?> body) {
    outbox!.add(action, body);
    notifyListeners();
  }

  /// [name]'s text from the coach, kept on the phone; while the coach is out of
  /// reach, or when it fails, the kept copy.
  Future<String> text(String name, String path) async {
    final kept = disk?.readText(name);
    if (kept != null && error != null) return kept;
    try {
      final got = await api.getText(path);
      disk?.writeText(name, got);
      return got;
    } on CoachApiException {
      if (kept == null) rethrow;
      return kept;
    }
  }

  /// The whole message of change [sha].
  Future<String> changeBody(String sha) async => str(
    CoachApi.decodeObject(
      await text('change/$sha.json', '/api/change/$sha'),
    )['body'],
  );

  /// The radar transforms per map.
  Future<Map<String, Overview>> overviews() => _once(
    _overviews,
    '',
    () async => {
      for (final MapEntry(:key, :value) in CoachApi.decodeObject(
        await text('radar.json', '/api/radar'),
      ).entries)
        if (value is Map<String, dynamic>) key: Overview.fromJson(value),
    },
  );

  /// The radar image [name] (`de_nuke` or `de_nuke_lower`).
  Future<Uint8List> radarImage(String name) => _once(_images, name, () async {
    final file = 'radar/$name.png';
    final kept = disk?.readBytes(file);
    if (kept != null && error != null) return kept;
    try {
      final bytes = await api.getBytes('/api/radar/$name.png');
      disk?.writeBytes(file, bytes);
      return bytes;
    } on CoachApiException {
      if (kept == null) rethrow;
      return kept;
    }
  });

  /// Match [id]'s 2D replay (the coach builds it on first ask).
  Future<Replay> replay(String id) => _once(
    _replays,
    id,
    () async => Replay.fromJson(
      CoachApi.decodeObject(await text('replay/$id.json', '/api/replay/$id')),
    ),
  );

  /// Where review [id]'s video plays from: the phone-sized copy kept on the
  /// phone, else the coach's original over the network.
  ({Uri uri, Map<String, String> headers}) videoSource(String id) =>
      _source('videos/$id.mp4', api.config.url('/api/video/$id'));

  /// Where the round clip at coach path [clip] plays from, likewise.
  ({Uri uri, Map<String, String> headers}) clipSource(String clip) =>
      _source(clipFile(clip), api.config.url(clip));

  ({Uri uri, Map<String, String> headers}) _source(String name, Uri remote) {
    final d = disk;
    if (d != null && d.has(name)) {
      return (uri: d.file(name).uri, headers: const {});
    }
    return (uri: remote, headers: api.config.headers);
  }

  /// [cache]'s [key], loaded once; a failed load is asked again next time.
  static Future<T> _once<T>(
    Map<String, Future<T>> cache,
    String key,
    Future<T> Function() load,
  ) => cache[key] ??= load().then(
    (v) => v,
    onError: (Object e, StackTrace s) {
      unawaited(cache.remove(key));
      return Future<T>.error(e, s);
    },
  );

  @override
  void dispose() {
    _disposed = true;
    _screen?.dispose();
    _timer?.cancel();
    super.dispose();
  }
}
