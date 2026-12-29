/// Crosshair height on the phone: drag to where his head will be, let go,
/// and he steps out.
library;

import 'dart:async';
import 'dart:math' as math;

import 'package:cs2_coach/phone/height_scene.dart';
import 'package:cs2_coach/phone/phone_run.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// One corner after the other.
class HeightScreen extends StatefulWidget {
  /// The go [run].
  const new(this.run, {this.rng, super.key});

  /// The go at it.
  final PhoneRun run;

  /// Picks the scenes (a seeded one in tests).
  final math.Random? rng;

  @override
  State<HeightScreen> createState() => _HeightScreenState();
}

class _HeightScreenState extends State<HeightScreen> {
  /// How much the crosshair moves for the finger: finer than one to one.
  static const _gain = 0.6;

  late final math.Random _rng = widget.rng ?? math.Random();
  late HeightScene _scene = HeightScene.random(_rng);
  late double _aim = _scene.start;
  (bool, String)? _told;
  Timer? _timer;

  void _drag(double dy, double width) {
    if (_told != null) return;
    final units = dy * _gain * _scene.distance / (HeightScene.focal * width);
    setState(() => _aim = (_aim - units).clamp(-200.0, 200.0));
  }

  void _letGo() {
    if (_told != null) return;
    final told = _scene.judge(_aim);
    unawaited(widget.run.answer(context, right: told.$1));
    setState(() => _told = told);
    if (told.$1) _timer = Timer(rightFor, _next);
  }

  void _next() => setState(() {
    _scene = HeightScene.random(_rng);
    _aim = _scene.start;
    _told = null;
  });

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: phoneBar(widget.run),
    body: SafeArea(
      top: false,
      child: FitScreen(
        Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Expanded(
              child: LayoutBuilder(
                builder: (context, box) => GestureDetector(
                  key: const ValueKey('scene'),
                  onVerticalDragUpdate: (d) => _drag(d.delta.dy, box.maxWidth),
                  onVerticalDragEnd: (_) => _letGo(),
                  child: TweenAnimationBuilder<double>(
                    key: ValueKey(_scene),
                    tween: Tween(begin: 0, end: _told == null ? 0 : 1),
                    duration: const Duration(milliseconds: 160),
                    builder: (context, out, _) => CustomPaint(
                      size: box.biggest,
                      painter: HeightPainter(_scene, _aim, out),
                    ),
                  ),
                ),
              ),
            ),
            SizedBox(height: 128, child: _panel(context)),
          ],
        ),
      ),
    ),
  );

  Widget _panel(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final told = _told;
    return Padding(
      padding: const EdgeInsets.all(AppSpacing.sm),
      child: FittedBox(
        fit: BoxFit.scaleDown,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: told == null
              ? [
                  Text(
                    'Drag to where his head will be,\nthen let go.',
                    textAlign: TextAlign.center,
                    style: text.titleMedium,
                  ),
                ]
              : [
                  Text(
                    told.$2,
                    style: text.displaySmall?.copyWith(
                      color: told.$1 ? AppPalette.success : AppPalette.danger,
                    ),
                  ),
                  if (!told.$1)
                    FilledButton(onPressed: _next, child: const Text('Next')),
                ],
        ),
      ),
    );
  }
}
