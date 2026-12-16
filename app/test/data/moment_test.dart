import 'package:cs2_coach/data/moment.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('moments read the coach JSON', () {
    final m = Moment.fromJson({
      't': 12,
      'title': 'peek',
      'shapes': [
        {'kind': 'rect', 'x': 0.1, 'y': 0.2, 'w': 0.3, 'h': 0.4, 'label': 'a'},
        {'kind': 'point', 'x': 1, 'y': 0},
      ],
    });
    expect(m.seconds, 12.0);
    expect(m.text, '');
    expect(m.shapes.first.values, {'x': 0.1, 'y': 0.2, 'w': 0.3, 'h': 0.4});
    expect(m.shapes.last.label, '');
    expect(Moment.fromJson({}).shapes, isEmpty);
  });
}
