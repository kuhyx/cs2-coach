/// Lineups from memory: the radar shows where the nade lands, he taps where
/// he stands, then picks how it is thrown.
library;

import 'dart:async';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:cs2_coach/data/metrics.dart';
import 'package:cs2_coach/phone/lineups.dart';
import 'package:cs2_coach/phone/phone_run.dart';
import 'package:cs2_coach/phone/phone_store.dart';
import 'package:cs2_coach/phone/quiz_view.dart';
import 'package:cs2_coach/screens/callouts_screen.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// One lineup being asked: where he stands, then how it is thrown.
class _Card {
  new(this.line, this.dots, this.hows) : asked = line.id;

  /// The lineup asked, whose box moves.
  final String asked;

  /// The lineup; the one he tapped when it makes the same throw.
  Lineup line;

  /// The places to pick from while it is new, none once he knew it.
  final List<Lineup> dots;

  /// The throws to pick from.
  List<String> hows;

  /// Where he tapped, and whether that was right.
  Px? tap;
  bool? stood;

  /// The throw he picked, and whether he has gone on to that question.
  int? picked;
  bool throwing = false;
}

/// The lineup drill on one map at a time.
class LineupsScreen extends StatefulWidget {
  /// The lineups [run] is about.
  const new(this.run, {this.rng, super.key});

  /// The go at it.
  final PhoneRun run;

  /// Shuffles the choices (a seeded one in tests).
  final math.Random? rng;

  @override
  State<LineupsScreen> createState() => _LineupsScreenState();
}

class _LineupsScreenState extends State<LineupsScreen> {
  late final math.Random _rng = widget.rng ?? math.Random();
  late Future<void> _loading = _load(null);
  late LineupBook _book;
  String? _map;
  Uint8List? _image;
  Uint8List? _lower;
  _Card? _card;
  Timer? _timer;

  PhoneCards get _cards => widget.run.store.phoneCards;

  /// Loads the book and [want]'s radar, the map he throws on most without one.
  Future<void> _load(String? want) async {
    final store = widget.run.store;
    _book = LineupBook(await store.lineups(), widget.run.drill);
    if (_book.maps.isEmpty) {
      throw const FormatException('The coach has no lineups yet.');
    }
    final map = want ?? _book.maps.first;
    _image = await store.radarImage(map);
    try {
      _lower = await store.radarImage('${map}_lower');
    } on Exception {
      _lower = null; // most maps have one floor
    }
    _map = map;
    _deal(null);
  }

  void _deal(Lineup? last) {
    final map = _map!;
    final l = _book.next(map, _cards, epochNow(), last: last);
    _card = _Card(
      l,
      _cards.box(l.id) == 0 ? _book.stands(map, l, _rng) : const [],
      _book.hows(map, l, _rng),
    );
  }

  /// Runs [then] by itself after a right answer; a miss waits for Next.
  void _told(_Card c, VoidCallback then, {required bool right}) {
    unawaited(widget.run.answer(context, right: right));
    _timer?.cancel();
    setState(() {});
    if (right) _timer = Timer(rightFor, then);
  }

  void _stand(_Card c, double x, double y) {
    if (c.stood != null) return;
    if (c.dots.isEmpty) {
      final hit = _book.from(_map!, c.line, x, y);
      c.stood = hit != null;
      if (hit != null && hit.id != c.asked) {
        c
          ..line = hit
          ..hows = _book.hows(_map!, hit, _rng);
      }
    } else {
      final near = c.dots.reduce(
        (a, b) => apart(b.pos, (x, y)) < apart(a.pos, (x, y)) ? b : a,
      );
      if (apart(near.pos, (x, y)) > 2 * LineupBook.slack) return;
      c.stood = near.id == c.asked;
    }
    c.tap = (x, y);
    _told(c, () => _throw(c), right: c.stood!);
  }

  void _throw(_Card c) => setState(() => c.throwing = true);

  void _pick(_Card c, int i) {
    if (c.picked != null) return;
    final right = c.hows[i] == c.line.how;
    c.picked = i;
    _cards.score(c.asked, epochNow(), right: right && c.stood!);
    _told(c, _next, right: right);
  }

  void _next() => setState(() => _deal(_card!.line));

  void _open(String? map) {
    _timer?.cancel();
    setState(() {
      _card = null;
      // may fail before the builder listens: it shows the error
      _loading = _load(map)..ignore();
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => FutureBuilder<void>(
    future: _loading,
    builder: (context, snap) => Scaffold(
      appBar: phoneBar(
        widget.run,
        actions: [
          if (_map case final map?)
            PopupMenuButton<String>(
              key: const ValueKey('map'),
              tooltip: 'Another map',
              onSelected: _open,
              itemBuilder: (_) => [
                for (final m in _book.maps)
                  PopupMenuItem(value: m, child: Text(mapName(m))),
              ],
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(mapName(map)),
                    const Icon(Icons.arrow_drop_down),
                  ],
                ),
              ),
            ),
        ],
      ),
      body: SafeArea(
        top: false,
        child: FitScreen(
          snap.hasError
              ? PhoneFailed(snap.error, () => _open(_map))
              : _card == null
              ? const Center(child: CircularProgressIndicator())
              : _body(_card!),
        ),
      ),
    ),
  );

  Widget _body(_Card c) => Column(
    children: [
      Expanded(child: _radar(c)),
      SizedBox(
        height: 224,
        // shrunk, not cut, under a big system font
        child: FittedBox(
          fit: BoxFit.scaleDown,
          child: SizedBox(width: 344, child: _panel(c)),
        ),
      ),
    ],
  );

  Widget _radar(_Card c) => Padding(
    padding: const EdgeInsets.all(AppSpacing.sm),
    child: Center(
      child: AspectRatio(
        aspectRatio: 1,
        child: LayoutBuilder(
          builder: (context, box) => GestureDetector(
            onTapUp: (d) => _stand(
              c,
              d.localPosition.dx * 1024 / box.maxWidth,
              d.localPosition.dy * 1024 / box.maxWidth,
            ),
            child: Stack(
              fit: StackFit.expand,
              children: [
                Image.memory(
                  (c.line.posLower ? _lower : null) ?? _image!,
                  fit: BoxFit.fill,
                  gaplessPlayback: true,
                ),
                CustomPaint(
                  painter: LineupPainter(
                    c.line.land,
                    dots: [
                      if (c.stood == null)
                        for (final d in c.dots) d.pos,
                    ],
                    stand: c.stood == null ? null : c.line.pos,
                    miss: c.stood ?? true ? null : c.tap,
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    ),
  );

  Widget _panel(_Card c) {
    final l = c.line;
    final missed = c.throwing
        ? c.picked != null && c.hows[c.picked!] != l.how
        : c.stood == false;
    final floor = l.landLower == l.posLower
        ? ''
        : l.landLower
        ? ', lands on the lower floor'
        : ', lands on the upper floor';
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          c.stood == null ? '${l.side}: ${l.target}$floor' : l.name,
          textAlign: TextAlign.center,
        ),
        Text(
          c.throwing
              ? 'How do you throw it?'
              : c.stood == null
              ? 'Where do you stand?'
              : c.stood!
              ? 'Right'
              : 'You stand here',
          style: Theme.of(context).textTheme.titleLarge,
        ),
        const SizedBox(height: AppSpacing.sm),
        if (c.throwing)
          ChoiceGrid(
            c.hows,
            (i) => _pick(c, i),
            right: c.picked == null ? null : c.hows.indexOf(l.how),
            picked: c.picked,
            height: 48,
          ),
        if (missed)
          FilledButton(
            onPressed: c.throwing ? _next : () => _throw(c),
            child: const Text('Next'),
          ),
      ],
    );
  }
}

/// Marks where a nade lands, and where he stands or may stand.
class LineupPainter extends CustomPainter {
  /// Draws the landing [land] with the places [dots] to pick from, or the
  /// right place [stand] and the wrong tap [miss].
  const new(this.land, {this.dots = const [], this.stand, this.miss});

  /// Where it lands.
  final Px land;

  /// The places to pick from.
  final List<Px> dots;

  /// Where he stands, once told.
  final Px? stand;

  /// Where he tapped wrong.
  final Px? miss;

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width / 1024;
    Offset at(Px p) => Offset(p.$1 * s, p.$2 * s);
    void dot(Px p, Color color, double r) => canvas
      ..drawCircle(at(p), r + 2, Paint()..color = Colors.black)
      ..drawCircle(at(p), r, Paint()..color = color);
    if (stand case final p?) {
      canvas.drawLine(
        at(p),
        at(land),
        Paint()
          ..color = Colors.white
          ..strokeWidth = 2,
      );
    }
    canvas
      ..drawCircle(
        at(land),
        12,
        Paint()..color = Colors.white.withValues(alpha: 0.4),
      )
      ..drawCircle(
        at(land),
        12,
        Paint()
          ..color = Colors.white
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2,
      );
    for (final d in dots) {
      dot(d, calloutColor, 9);
    }
    if (stand case final p?) dot(p, AppPalette.success, 7);
    if (miss case final p?) dot(p, AppPalette.danger, 5);
  }

  @override
  bool shouldRepaint(LineupPainter old) =>
      old.land != land ||
      old.stand != stand ||
      old.miss != miss ||
      old.dots.length != dots.length;
}
