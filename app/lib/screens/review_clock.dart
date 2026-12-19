/// A round review's active time: only the seconds he is really at it count
/// toward the week's review hours, with no cap (kuhy, 2026-12-19: "why the
/// cap? and why this method, I might open this page and go away completely,
/// that's useless").
library;

import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

/// Seconds of input that keep the review active after it.
const activeAfterInput = 60;

/// The seconds counted so far.
class ReviewClock extends ChangeNotifier {
  int _seconds = 0;
  int _idle = activeAfterInput;

  /// The active seconds counted.
  int get seconds => _seconds;

  /// The whole minutes counted.
  int get minutes => _seconds ~/ 60;

  /// He did something: a tap, a scroll, a key, typing.
  void input() => _idle = 0;

  /// One second passed: it counts when [visible] and he either watches the
  /// replay ([playing]) or did something in the last minute.
  void tick({required bool visible, required bool playing}) {
    final active = playing || _idle < activeAfterInput;
    if (_idle < activeAfterInput) _idle++;
    if (!visible || !active) return;
    final before = minutes;
    _seconds++;
    if (minutes != before) notifyListeners();
  }
}

/// Counts [clock] over [child]: pointer and keys on it mark input, the app
/// leaving the front (another window focused, hidden) or another page over
/// it stop the count; [playing] tells whether its replay plays.
class ActiveTime extends StatefulWidget {
  /// [child], counted on [clock].
  const new({
    required this.clock,
    required this.playing,
    required this.child,
    super.key,
  });

  /// The count.
  final ReviewClock clock;

  /// Whether the replay plays now.
  final bool Function() playing;

  /// The page.
  final Widget child;

  @override
  State<ActiveTime> createState() => _ActiveTimeState();
}

class _ActiveTimeState extends State<ActiveTime> with WidgetsBindingObserver {
  late final Timer _timer;
  AppLifecycleState? _life = WidgetsBinding.instance.lifecycleState;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    HardwareKeyboard.instance.addHandler(_key);
    widget.clock.input();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      final front = _life == null || _life == AppLifecycleState.resumed;
      widget.clock.tick(
        visible: front && (ModalRoute.isCurrentOf(context) ?? true),
        playing: widget.playing(),
      );
    });
  }

  bool _key(KeyEvent e) {
    widget.clock.input();
    return false;
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) => _life = state;

  @override
  void dispose() {
    _timer.cancel();
    HardwareKeyboard.instance.removeHandler(_key);
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Listener(
    behavior: HitTestBehavior.translucent,
    onPointerDown: (_) => widget.clock.input(),
    onPointerMove: (_) => widget.clock.input(),
    onPointerHover: (_) => widget.clock.input(),
    onPointerSignal: (_) => widget.clock.input(),
    child: widget.child,
  );
}
