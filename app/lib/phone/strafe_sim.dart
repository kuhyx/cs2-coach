/// The counter-strafe drill's movement: CS2's own ground friction and
/// acceleration for a man with an AK, on two keys and a trigger.
library;

import 'dart:math' as math;

/// One shot: whether he had stopped with the opposite key, in one line.
class StrafeShot {
  /// A shot judged [right], told as [text].
  const new(this.text, {required this.right});

  /// The result, such as "STOPPED 92 ms".
  final String text;

  /// Whether it counts.
  final bool right;
}

/// A man running left and right.
class StrafeSim {
  /// His top speed with an AK, in units a second.
  static const double top = 215;

  /// Faster than this a shot is not accurate (coach/duelmath.py).
  static const double still = top * 0.34;

  /// He must have run this fast before a stop counts.
  static const double running = 150;

  /// Later than this after the run it is no counter-strafe any more.
  static const double late = 0.4;
  static const double _dt = 1 / 128;
  static const _accel = 5.5;
  static const _friction = 5.2;
  static const _stopSpeed = 80.0;

  final _held = <int>{};
  double _t = 0;

  /// His speed, to the right positive.
  double speed = 0;

  /// Where he is, to the right positive.
  double x = 0;

  /// The direction of the run a stop is judged on, null before one.
  int? _ran;
  double? _left;
  bool _countered = false;

  /// Whether he stands with no key held.
  bool get idle => _held.isEmpty && speed == 0;

  /// The keys held: -1 is A, 1 is D.
  Set<int> get held => _held;

  /// Both keys at once cancel out, as in the game.
  int get _wish => _held.fold(0, (a, b) => a + b);

  /// Presses key [dir] at [now] seconds.
  void press(int dir, double now) {
    to(now);
    _held.add(dir);
  }

  /// Lets key [dir] go at [now].
  void release(int dir, double now) {
    to(now);
    _held.remove(dir);
  }

  /// Moves him on to [now]; time he stood idle is skipped.
  void to(double now) {
    if (idle) _t = now;
    while (_t + _dt <= now) {
      _t += _dt;
      _step();
    }
  }

  void _step() {
    final v = speed.abs();
    final drop = math.max(v, _stopSpeed) * _friction * _dt;
    speed = v <= drop ? 0 : speed * (v - drop) / v;
    final wish = _wish;
    final add = top - speed * wish;
    if (wish != 0 && add > 0) {
      speed += wish * math.min(add, _accel * top * _dt);
    }
    x += speed * _dt;
    if (wish != 0 && speed * wish >= running) {
      _ran = wish;
      _left = null;
      _countered = false;
    } else if (_ran != null && wish != _ran) {
      _left ??= _t;
      _countered = _countered || wish == -_ran!;
    }
  }

  /// Shoots at [now]; null when he has not run since the last shot.
  StrafeShot? shoot(double now) {
    to(now);
    if (_ran == null) return null;
    final s = _t - (_left ?? _t);
    final ms = '${(s * 1000).round()} ms';
    _ran = null;
    if (speed.abs() > still) {
      return StrafeShot('MOVING ${speed.abs().round()} u/s', right: false);
    }
    if (!_countered) return StrafeShot('SLID $ms', right: false);
    if (s > late) return StrafeShot('LATE $ms', right: false);
    return StrafeShot('STOPPED $ms', right: true);
  }
}
