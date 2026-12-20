/// The app's one source of truth: the coach's state, kept fresh.
library;

import 'dart:async';
import 'dart:typed_data';

import 'package:cs2_coach/data/changes.dart';
import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/data/health.dart';
import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/overview.dart';
import 'package:cs2_coach/data/replay.dart';
import 'package:cs2_coach/data/state.dart';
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
  });

  /// The coach.
  final CoachApi api;

  /// The poll interval with no drill running.
  final Duration idle;

  /// The poll interval while a drill runs.
  final Duration busy;

  /// The last state, null before the first load.
  CoachState? state;

  /// Each drill's changes since he last played it, to rate (by drill id).
  Map<String, DrillChanges> changes = const {};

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

  Timer? _timer;
  bool _disposed = false;
  final _overviews = <String, Future<Map<String, Overview>>>{};
  final _replays = <String, Future<Replay>>{};
  final _images = <String, Future<Uint8List>>{};

  /// Loads the state now and keeps polling.
  Future<void> refresh() async {
    _timer?.cancel();
    try {
      final raw = await api.getJson('/api/app/state');
      state = CoachState.fromJson(raw);
      changes = parseChanges(raw['changes']);
      error = null;
      errorStatus = null;
    } on CoachApiException catch (e) {
      error = '$e';
      errorStatus = e.status;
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
    _timer = Timer(state?.active == null ? idle : busy, refresh);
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

  /// Posts [action] with [body], then reloads; a failure is rethrown.
  Future<void> act(String action, Map<String, Object?> body) async {
    await api.post(action, body);
    await refresh();
  }

  /// The whole message of change [sha].
  Future<String> changeBody(String sha) async =>
      str((await api.getJson('/api/change/$sha'))['body']);

  /// The radar transforms per map.
  Future<Map<String, Overview>> overviews() => _once(
    _overviews,
    '',
    () async => {
      for (final MapEntry(:key, :value) in (await api.getJson(
        '/api/radar',
      )).entries)
        if (value is Map<String, dynamic>) key: Overview.fromJson(value),
    },
  );

  /// The radar image [name] (`de_nuke` or `de_nuke_lower`).
  Future<Uint8List> radarImage(String name) =>
      _once(_images, name, () => api.getBytes('/api/radar/$name.png'));

  /// Match [id]'s 2D replay (the coach builds it on first ask).
  Future<Replay> replay(String id) => _once(
    _replays,
    id,
    () async => Replay.fromJson(await api.getJson('/api/replay/$id')),
  );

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
    _timer?.cancel();
    super.dispose();
  }
}
