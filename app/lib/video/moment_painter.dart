/// Claude's marks over a video frame: red rectangles, circles, arrows and
/// points, with their labels (coordinates are fractions of the frame).
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/moment.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// Seconds a moment's marks stay up after its time (and 0.5 s before).
const momentShows = 4.0;

/// The moments whose marks show at [seconds].
List<Moment> activeMoments(List<Moment> moments, double seconds) => [
  for (final m in moments)
    if (seconds >= m.seconds - 0.5 && seconds <= m.seconds + momentShows) m,
];

/// Paints [shapes] over a frame of the paint's size.
class MomentPainter extends CustomPainter {
  /// A painter of [shapes].
  const new(this.shapes);

  /// What to draw.
  final List<MomentShape> shapes;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;
    final stroke = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = math.max<double>(2, w / 300)
      // wcag-ok: on a dark picture, alike in both themes
      ..color = AppPalette.danger;
    for (final s in shapes) {
      double v(String k) => s.values[k] ?? 0;
      final at = Offset(v('x') * w, v('y') * h);
      switch (s.kind) {
        case 'rect':
          canvas.drawRect(at & Size(v('w') * w, v('h') * h), stroke);
        case 'circle':
          canvas.drawCircle(at, v('r') * w, stroke);
        case 'arrow':
          final to = Offset(v('x2') * w, v('y2') * h);
          final angle = (to - at).direction;
          final head = stroke.strokeWidth * 5;
          canvas
            ..drawLine(at, to, stroke)
            ..drawLine(to, to - Offset.fromDirection(angle - 0.5, head), stroke)
            ..drawLine(
              to,
              to - Offset.fromDirection(angle + 0.5, head),
              stroke,
            );
        default:
          canvas
            ..drawCircle(at, stroke.strokeWidth * 2, stroke)
            ..drawCircle(
              at,
              stroke.strokeWidth * 1.2,
              // wcag-ok: on a dark picture, alike in both themes
              Paint()..color = AppPalette.danger,
            );
      }
      if (s.label.isNotEmpty) {
        TextPainter(
            text: TextSpan(
              text: s.label,
              style: TextStyle(
                color: Colors.white,
                // wcag-ok: on a dark picture, alike in both themes
                backgroundColor: AppPalette.danger,
                fontSize: math.max<double>(11, w / 60),
              ),
            ),
            textDirection: TextDirection.ltr,
          )
          ..layout(maxWidth: w / 2)
          ..paint(canvas, at.translate(4, -math.max<double>(16, w / 40)));
      }
    }
  }

  @override
  bool shouldRepaint(MomentPainter old) => old.shapes != shapes;
}
