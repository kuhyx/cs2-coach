/// The head height drill's scene: a corner he looks at, on a floor higher or
/// lower than his own, drawn in perspective.
library;

import 'dart:math' as math;

import 'package:flutter/rendering.dart';

/// One angle to hold; lengths in game units, heights over his own eyes.
class HeightScene {
  /// The corner [distance] away on a floor [step] higher, the crosshair
  /// starting [off] too high.
  const new(this.distance, this.step, this.off);

  /// A scene picked by [rng].
  factory random(math.Random rng) => HeightScene(
    250 + rng.nextInt(351).toDouble(),
    rng.nextInt(18) * 8 - 64,
    (30 + rng.nextInt(50)) * (rng.nextBool() ? 1 : -1),
  );

  /// A standing man's eyes over his feet, and so his head's middle.
  static const double eye = 64;

  /// This close to the middle of the head hits it.
  static const double head = 6;

  /// The picture's focal length over its width: CS2's own view, narrowed to
  /// a phone held upright.
  static const double focal = 1.6;

  /// How far the corner is.
  final double distance;

  /// How much higher than his the enemy stands.
  final double step;

  /// How much too high the crosshair starts.
  final double off;

  /// The first crosshair height at the corner.
  double get start => step + off;

  /// Whether the crosshair at height [aim] hits the head, and the result.
  (bool, String) judge(double aim) {
    final by = aim - step;
    final cm = (by.abs() * 2.54).round();
    return by.abs() <= head
        ? (true, 'HEAD')
        : (false, '${by > 0 ? 'HIGH' : 'LOW'} $cm cm');
  }
}

/// Draws a [HeightScene] with the crosshair in the middle.
class HeightPainter extends CustomPainter {
  /// [scene] seen with the crosshair at height [aim]; the enemy is [out] of
  /// his cover from 0 to 1.
  const new(this.scene, this.aim, this.out);

  /// The scene.
  final HeightScene scene;

  /// The crosshair's height at the corner.
  final double aim;

  /// How far the enemy has stepped out.
  final double out;

  static const _wall = 140.0;
  static const _top = 220.0;
  static const _near = 40.0;

  @override
  void paint(Canvas canvas, Size size) {
    final f = HeightScene.focal * size.width;
    final d = scene.distance;
    final cx = size.width / 2;
    final horizon = size.height / 2 + aim * f / d;
    Offset at(double x, double y, double z) =>
        Offset(cx + f * x / z, horizon - f * y / z);
    void quad(Color color, List<Offset> p) =>
        canvas.drawPath(Path()..addPolygon(p, true), Paint()..color = color);
    final grid = Paint()
      ..color = const Color(0x55000000)
      ..strokeWidth = 1;

    const mine = -HeightScene.eye;
    final his = mine + scene.step;
    final edge = d * 0.55;
    final end = d + 300;
    void floor(Color color, double y, double from, double to) {
      quad(color, [
        at(-_wall, y, from),
        at(_wall, y, from),
        at(_wall, y, to),
        at(-_wall, y, to),
      ]);
      for (var z = from; z < to; z += 64) {
        canvas.drawLine(at(-_wall, y, z), at(_wall, y, z), grid);
      }
      for (final x in const [-70.0, 0.0, 70.0]) {
        canvas.drawLine(at(x, y, from), at(x, y, to), grid);
      }
    }

    canvas
      ..clipRect(Offset.zero & size)
      ..drawRect(Offset.zero & size, Paint()..color = const Color(0xFF9FC4DD));
    final low = math.min(mine, his);
    quad(const Color(0xFFB79F78), [
      at(-_wall, his, end),
      at(_wall, his, end),
      at(_wall, _top, end),
      at(-_wall, _top, end),
    ]);
    for (final side in const [-_wall, _wall]) {
      quad(Color(side < 0 ? 0xFFA58D66 : 0xFF98805B), [
        at(side, low, _near),
        at(side, low, end),
        at(side, _top, end),
        at(side, _top, _near),
      ]);
    }
    // a floor over his eyes is not seen
    if (his < 0) floor(const Color(0xFFC9B48C), his, edge, end);
    _enemy(canvas, at, f / d, his);
    // the cover he steps out from
    quad(const Color(0xFF7D6847), [
      at(20, his, d - 16),
      at(_wall, his, d - 16),
      at(_wall, _top, d - 16),
      at(20, _top, d - 16),
    ]);
    if (his > mine) {
      quad(const Color(0xFF8C7650), [
        at(-_wall, mine, edge),
        at(_wall, mine, edge),
        at(_wall, his, edge),
        at(-_wall, his, edge),
      ]);
    }
    floor(const Color(0xFFD6C39C), mine, _near, edge);
    _crosshair(canvas, size.center(Offset.zero));
  }

  @override
  bool shouldRepaint(HeightPainter old) =>
      old.scene != scene || old.aim != aim || old.out != out;

  void _enemy(
    Canvas canvas,
    Offset Function(double, double, double) at,
    double px,
    double feet,
  ) {
    final x = 60 * (1 - out);
    final z = scene.distance;
    void box(double half, double from, double to, Color color) =>
        canvas.drawRect(
          Rect.fromPoints(
            at(x - half, feet + from, z),
            at(x + half, feet + to, z),
          ),
          Paint()..color = color,
        );
    box(7, 0, 32, const Color(0xFF39424E));
    box(10, 32, 56, const Color(0xFF55606E));
    canvas.drawCircle(
      at(x, feet + HeightScene.eye, z),
      HeightScene.head * px,
      Paint()..color = const Color(0xFFE0A27C),
    );
  }

  static void _crosshair(Canvas canvas, Offset c) {
    for (final (color, width) in const [
      (Color(0xFF000000), 4.0),
      (Color(0xFF00FF66), 2.0),
    ]) {
      final pen = Paint()
        ..color = color
        ..strokeWidth = width;
      for (final d in const [
        Offset(1, 0),
        Offset(-1, 0),
        Offset(0, 1),
        Offset(0, -1),
      ]) {
        canvas.drawLine(c + d * 4, c + d * 12, pen);
      }
    }
  }
}
