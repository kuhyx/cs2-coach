import 'dart:ui' as ui;

import 'package:cs2_coach/data/moment.dart';
import 'package:cs2_coach/video/moment_painter.dart';
import 'package:cs2_coach/video/review_video.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  const shapes = [
    MomentShape('rect', {'x': 0.1, 'y': 0.1, 'w': 0.2, 'h': 0.2}, 'box'),
    MomentShape('circle', {'x': 0.5, 'y': 0.5, 'r': 0.1}, ''),
    MomentShape('arrow', {'x': 0.1, 'y': 0.9, 'x2': 0.5, 'y2': 0.5}, 'go'),
    MomentShape('point', {'x': 0.7}, 'here'),
  ];
  const a = Moment(10, 'a', 'ta', shapes);
  const b = Moment(30, 'b', 'tb', []);

  test('a moment shows from 0.5 s before to 4 s after', () {
    expect(activeMoments([a, b], 9.4), isEmpty);
    expect(activeMoments([a, b], 9.5), [a]);
    expect(activeMoments([a, b], 14), [a]);
    expect(activeMoments([a, b], 30), [b]);
  });

  test('paints every shape kind and the ticks', () {
    final recorder = ui.PictureRecorder();
    final canvas = Canvas(recorder);
    const MomentPainter(shapes).paint(canvas, const Size(640, 360));
    const MomentTicks([a, b], 60).paint(canvas, const Size(300, 40));
    recorder.endRecording().dispose();
    expect(
      const MomentPainter(shapes).shouldRepaint(const MomentPainter([])),
      isTrue,
    );
    expect(
      const MomentTicks([a], 60).shouldRepaint(const MomentTicks([a], 30)),
      isTrue,
    );
  });
}
