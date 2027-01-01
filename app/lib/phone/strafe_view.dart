/// The counter-strafe drill on the phone: hold a key to run, stop with the
/// other one, shoot.
library;

import 'dart:async';

import 'package:cs2_coach/phone/phone_run.dart';
import 'package:cs2_coach/phone/strafe_sim.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/scheduler.dart';
import 'package:material_ui/material_ui.dart';

final _watch = Stopwatch()..start();

double _seconds() => _watch.elapsedMicroseconds / 1e6;

/// The left thumb on A and D, the right one on FIRE.
class StrafeScreen extends StatefulWidget {
  /// The go [run]; [clock] gives the seconds (a set one in tests).
  const new(this.run, {this.clock = _seconds, super.key});

  /// The go at it.
  final PhoneRun run;

  /// The time, in seconds.
  final double Function() clock;

  @override
  State<StrafeScreen> createState() => _StrafeScreenState();
}

class _StrafeScreenState extends State<StrafeScreen>
    with SingleTickerProviderStateMixin {
  final _sim = StrafeSim();
  late final Ticker _ticker = createTicker(_tick);
  StrafeShot? _shot;

  void _tick(Duration _) {
    setState(() => _sim.to(widget.clock()));
    if (_sim.idle) _ticker.stop();
  }

  void _press(int dir) {
    _sim.press(dir, widget.clock());
    if (!_ticker.isActive) _ticker.start();
  }

  void _release(int dir) => _sim.release(dir, widget.clock());

  void _fire() {
    final shot = _sim.shoot(widget.clock());
    if (shot == null) return;
    unawaited(widget.run.answer(context, right: shot.right));
    setState(() => _shot = shot);
  }

  @override
  void dispose() {
    _ticker.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AppPage(
    name: widget.run.drill.title,
    body: SafeArea(
      top: false,
      // off the floating back button: it would lie on the FIRE pad
      minimum: backRoom(),
      child: FitScreen(
        Padding(
          padding: const EdgeInsets.all(AppSpacing.md),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Expanded(child: Center(child: _told(context))),
              SizedBox(
                height: 120,
                child: CustomPaint(
                  painter: RunnerPainter(
                    _sim.x,
                    Theme.of(context).colorScheme.onSurface,
                  ),
                ),
              ),
              SizedBox(
                height: AppSpacing.xl,
                child: Center(child: Text(widget.run.minutes)),
              ),
              SizedBox(
                height: 160,
                child: Row(
                  children: [
                    _pad('A', () => _press(-1), () => _release(-1)),
                    _pad('D', () => _press(1), () => _release(1)),
                    const SizedBox(width: AppSpacing.md),
                    _pad('FIRE', _fire, () {}, flex: 2),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    ),
  );

  Widget _told(BuildContext context) {
    final shot = _shot;
    final text = Theme.of(context).textTheme;
    return FittedBox(
      fit: BoxFit.scaleDown,
      child: shot == null
          ? Text(
              'D → A → FIRE',
              textAlign: TextAlign.center,
              style: text.headlineSmall,
            )
          : Text(
              shot.text,
              style: text.displaySmall?.copyWith(
                color: shot.right
                    ? context.statusColors.success
                    : context.statusColors.danger,
              ),
            ),
    );
  }

  Widget _pad(
    String label,
    VoidCallback down,
    VoidCallback up, {
    int flex = 1,
  }) => Expanded(
    flex: flex,
    child: Padding(
      padding: const EdgeInsets.all(AppSpacing.xs),
      child: Listener(
        key: ValueKey('pad-$label'),
        onPointerDown: (_) => down(),
        onPointerUp: (_) => up(),
        onPointerCancel: (_) => up(),
        child: AppCard(
          padding: EdgeInsets.zero,
          child: Center(
            child: FittedBox(
              child: Text(
                label,
                style: Theme.of(context).textTheme.headlineMedium,
              ),
            ),
          ),
        ),
      ),
    ),
  );
}

/// A man in the middle, the ground moving under him.
class RunnerPainter extends CustomPainter {
  /// The man at [x] units, drawn in [color].
  const new(this.x, this.color);

  static const _post = 64.0;

  /// Where he is.
  final double x;

  /// The lines' color.
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final line = Paint()
      ..color = color.withValues(alpha: 0.5)
      ..strokeWidth = 2;
    final (w, h) = (size.width, size.height);
    canvas
      ..clipRect(Offset.zero & size)
      ..drawLine(Offset(0, h - 1), Offset(w, h - 1), line);
    for (var p = w / 2 - x % _post - 4 * _post; p < w; p += _post) {
      canvas.drawLine(Offset(p, h - 24), Offset(p, h), line);
    }
    final man = Paint()..color = color;
    canvas
      ..drawCircle(Offset(w / 2, h - 90), 10, man)
      ..drawRRect(
        RRect.fromLTRBR(
          w / 2 - 9,
          h - 78,
          w / 2 + 9,
          h - 4,
          const Radius.circular(6),
        ),
        man,
      );
  }

  @override
  bool shouldRepaint(RunnerPainter old) => old.x != x || old.color != color;
}
