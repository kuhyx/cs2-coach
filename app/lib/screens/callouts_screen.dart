/// Callouts: the map names learned off the game (kuhy, 2026-12-20: "I seem
/// to be lacking knowledge about position names ... learned in cs2_coach
/// even without need to play in game itself"). A map list with the names
/// known, and per map one calm question at a time: a new name is shown on
/// the radar with four names to pick from, a name he got right once is
/// asked as "Tap Long A". Each question is in English or in Polish, and now
/// and then one name is asked in the other language (kuhy, 2026-12-29: "map
/// location and names drills (Polish and English)").
library;

import 'dart:async';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:cs2_coach/data/callouts.dart';
import 'package:cs2_coach/data/lock_days.dart';
import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/metrics.dart';
import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/phone/phone_run.dart';
import 'package:cs2_coach/services/callout_store.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// [error]'s message with a Try again button that calls [retry].
Widget _failed(Object? error, VoidCallback retry) => Center(
  child: Column(
    mainAxisSize: MainAxisSize.min,
    children: [
      EmptyState(
        icon: Icons.cloud_off,
        title: 'No map names',
        message: '$error',
      ),
      TextButton(onPressed: retry, child: const Text('Try again')),
    ],
  ),
);

/// The maps, the ones he plays most first, each with its names known.
class CalloutsScreen extends StatefulWidget {
  /// The maps of [store]'s coach.
  const new(this.store, {this.day, super.key});

  /// The coach.
  final CoachStore store;

  /// The plan day its minutes are for, null for today.
  final String? day;

  @override
  State<CalloutsScreen> createState() => _CalloutsScreenState();
}

class _CalloutsScreenState extends State<CalloutsScreen> {
  late Future<List<CalloutMap>> _maps = _load();

  Future<List<CalloutMap>> _load() => widget.store.loadCalloutMaps();

  void _reload() => setState(() {
    _maps = _load();
  });

  // the quiz pays today's minutes like any phone drill: closed on a paid day
  // too (kuhy, 2026-12-29: "dont allow me to do extra drill that day")
  @override
  Widget build(BuildContext context) =>
      widget.day == null && (widget.store.state?.todayDone ?? false)
      ? Padding(
          padding: const EdgeInsets.all(AppSpacing.md),
          child: DoneToday(bank: widget.store.state!.bankPaid),
        )
      : _list();

  Widget _list() => FutureBuilder<List<CalloutMap>>(
    future: _maps,
    builder: (context, snap) {
      if (snap.hasError) return _failed(snap.error, _reload);
      final maps = snap.data;
      if (maps == null) return const Center(child: CircularProgressIndicator());
      if (maps.isEmpty) {
        return const EmptyState(
          icon: Icons.place,
          title: 'No map names yet',
          message: 'The coach reads them from the game files after an update.',
        );
      }
      Widget row(BuildContext context, int i) {
        final m = maps[i];
        return ListTile(
          // shrunk to one line: wide letters (ANC) wrap in the circle
          leading: CircleAvatar(
            child: Padding(
              padding: const EdgeInsets.all(AppSpacing.xs),
              child: FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(mapCode(m.map)),
              ),
            ),
          ),
          title: Text(mapName(m.map)),
          subtitle: Text(
            '${m.known} of ${m.total} names known'
            '${m.due > 0 ? ' · ${m.due} to repeat' : ''}',
          ),
          trailing: const Icon(Icons.chevron_right),
          onTap: () async {
            await Navigator.push(
              context,
              MaterialPageRoute<void>(
                builder: (_) => CalloutQuizScreen(
                  store: widget.store,
                  map: m,
                  day: widget.day,
                ),
              ),
            );
            if (!mounted) return;
            _reload();
            // these minutes may have paid the day
            await widget.store.refresh();
            if (mounted) setState(() {});
          },
        );
      }

      return FitList(count: maps.length, extent: 76, item: row);
    },
  );
}

typedef _Loaded = (CalloutQuiz, Uint8List, Uint8List?);

/// One map's quiz: one name at a time.
class CalloutQuizScreen extends StatefulWidget {
  /// The quiz of [map].
  const new({
    required this.store,
    required this.map,
    this.rng,
    this.day,
    super.key,
  });

  /// The coach.
  final CoachStore store;

  /// The map.
  final CalloutMap map;

  /// Shuffles the choices (a seeded one in tests).
  final math.Random? rng;

  /// The plan day its minutes are for, null for today.
  final String? day;

  @override
  State<CalloutQuizScreen> createState() => _CalloutQuizScreenState();
}

class _CalloutQuizScreenState extends State<CalloutQuizScreen> {
  late Future<_Loaded> _loading = _load();
  late final math.Random _rng = widget.rng ?? math.Random();
  CalloutQuiz? _quiz;
  Callout? _ask;
  List<String> _choices = const [];
  late final _run = PhoneRun(widget.store, PhoneDrill.names, day: widget.day);

  /// Whether the names to pick from or to tap are the Polish ones.
  bool _polish = false;

  /// Whether the other language's name is asked, not the place.
  bool _words = false;

  /// Null while asking; then whether he was right.
  bool? _right;

  /// Where he tapped, in radar pixels.
  (double, double)? _tap;

  String get _map => widget.map.map;

  /// The last answer's save, waited for before the next name is asked.
  Future<void> _saving = Future.value();

  /// Whether the lower floor's radar is missing: its names are not asked.
  bool _noLower = false;

  Future<CalloutQuiz> _fetch() async {
    final quiz = CalloutQuiz.fromJson(await widget.store.loadCalloutQuiz(_map));
    if (!_noLower) return quiz;
    return CalloutQuiz(quiz.map, [
      ...quiz.places.where((c) => !c.lower),
    ], knownAt: quiz.knownAt);
  }

  Future<_Loaded> _load() async {
    var quiz = await _fetch();
    final image = await widget.store.radarImage(_map);
    Uint8List? lower;
    if (quiz.hasLower) {
      try {
        lower = await widget.store.radarImage('${_map}_lower');
      } on Exception {
        _noLower = true;
        quiz = await _fetch();
      }
    }
    _start(quiz, null);
    return (quiz, image, lower);
  }

  void _start(CalloutQuiz quiz, String? last) {
    _quiz = quiz;
    _ask = quiz.next(last);
    final ask = _ask;
    final pl = ask != null && ask.pl.isNotEmpty;
    _polish = pl && _rng.nextBool();
    _words = pl && ask.box > 0 && ask.pl != ask.name && _rng.nextInt(4) == 0;
    _choices = ask == null
        ? const []
        : quiz.choices(ask, _rng, polish: _polish);
    _right = null;
    _tap = null;
  }

  void _answer(bool right) {
    unawaited(_run.answer(context, right: right));
    setState(() => _right = right);
    // a translation says nothing about where the place is
    if (!_words) _saving = _save(_ask!.place, right);
  }

  Future<void> _save(String place, bool right) async {
    try {
      await widget.store.answerCallout(_map, place, right: right);
    } on Exception catch (e) {
      if (mounted) showError(context, 'Not saved: $e');
    }
  }

  Future<void> _next() async {
    final last = _ask?.place;
    await _saving;
    try {
      final quiz = await _fetch();
      if (mounted) setState(() => _start(quiz, last));
    } on Exception catch (e) {
      if (mounted) showError(context, '$e');
    }
  }

  void _tapped(Offset at, double width) {
    final ask = _ask;
    if (_right != null || ask == null || ask.box == 0 || _words) return;
    final (x, y) = (at.dx * 1024 / width, at.dy * 1024 / width);
    _tap = (x, y);
    _answer(_quiz!.hits(ask, x, y, polish: _polish));
  }

  @override
  Widget build(BuildContext context) => FutureBuilder<_Loaded>(
    future: _loading,
    builder: (context, snap) {
      final q = _quiz;
      return Scaffold(
        appBar: AppBar(
          title: Text(
            q == null
                ? mapName(_map)
                : '${mapName(_map)} · ${q.known} of ${q.places.length} known',
          ),
          actions: [
            Padding(
              padding: const EdgeInsets.only(right: AppSpacing.md),
              child: Text(_run.minutes),
            ),
          ],
        ),
        body: SafeArea(top: false, child: FitScreen(_body(snap))),
      );
    },
  );

  Widget _body(AsyncSnapshot<_Loaded> snap) {
    if (snap.hasError) {
      return _failed(
        snap.error,
        () => setState(() {
          _loading = _load();
        }),
      );
    }
    final data = snap.data;
    if (data == null) return const Center(child: CircularProgressIndicator());
    final ask = _ask;
    if (ask == null) {
      return const EmptyState(
        icon: Icons.place,
        title: 'No names on this map',
        message: 'The game has no place names drawn for it.',
      );
    }
    final (_, image, lower) = data;
    return Column(
      children: [
        Expanded(child: _radar(ask, ask.lower ? lower! : image)),
        SizedBox(
          height: 168,
          // shrunk, not cut, under a big system font
          child: FittedBox(
            fit: BoxFit.scaleDown,
            child: SizedBox(width: 360, child: _panel(context, ask)),
          ),
        ),
      ],
    );
  }

  Widget _radar(Callout ask, Uint8List image) {
    final shown = ask.box == 0 || _right != null;
    return Padding(
      padding: const EdgeInsets.all(AppSpacing.sm),
      child: Center(
        child: AspectRatio(
          aspectRatio: 1,
          child: LayoutBuilder(
            builder: (context, box) => GestureDetector(
              onTapUp: (d) => _tapped(d.localPosition, box.maxWidth),
              child: Stack(
                fit: StackFit.expand,
                children: [
                  Image.memory(image, fit: BoxFit.fill, gaplessPlayback: true),
                  CustomPaint(
                    painter: CalloutPainter(
                      shown ? ask.shown : const [],
                      _tap,
                      calloutColor,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _panel(BuildContext context, Callout ask) {
    final big = Theme.of(context).textTheme.titleLarge;
    final right = _right;
    if (right != null) {
      return Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            right ? 'Right: ${ask.both}' : 'It was ${ask.both}',
            style: big,
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: AppSpacing.md),
          FilledButton(onPressed: _next, child: const Text('Next')),
        ],
      );
    }
    final name = ask.named(polish: _polish);
    if (ask.box > 0 && !_words) {
      return Text('Tap $name', style: big, textAlign: TextAlign.center);
    }
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          !_words
              ? 'What is this called?'
              : _polish
              ? 'What is ${ask.name} in Polish?'
              : 'What is ${ask.pl} in English?',
          style: big,
          textAlign: TextAlign.center,
        ),
        const SizedBox(height: AppSpacing.sm),
        for (var r = 0; r < _choices.length; r += 2)
          Row(
            children: [
              for (final choice in _choices.skip(r).take(2))
                Expanded(
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.xs),
                    child: OutlinedButton(
                      onPressed: () => _answer(choice == name),
                      child: Text(choice, maxLines: 1),
                    ),
                  ),
                ),
            ],
          ),
      ],
    );
  }
}

/// The asked place's color: cyan, which no radar has. The app's amber is the
/// ground of Anubis (43% of its radar) and the doors and ramps of others.
const calloutColor = Color(0xFF00E5FF);

/// Fills a place's outlines and marks a tap, on the 1024 px radar.
class CalloutPainter extends CustomPainter {
  /// Draws [polys] in [color], and [tap] when he tapped.
  const new(this.polys, this.tap, this.color);

  /// The outlines to fill.
  final List<CalloutPoly> polys;

  /// Where he tapped, in radar pixels.
  final (double, double)? tap;

  /// The highlight.
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width / 1024;
    final fill = Paint()..color = color.withValues(alpha: 0.45);
    final line = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2;
    for (final p in polys) {
      final path = Path()
        ..addPolygon([
          for (final (x, y) in p.points) Offset(x * s, y * s),
        ], true);
      canvas
        ..drawPath(path, fill)
        ..drawPath(path, line);
    }
    final t = tap;
    if (t != null) {
      canvas.drawCircle(Offset(t.$1 * s, t.$2 * s), 6, Paint()..color = color);
    }
  }

  @override
  bool shouldRepaint(CalloutPainter old) =>
      old.polys != polys || old.tap != tap || old.color != color;
}
