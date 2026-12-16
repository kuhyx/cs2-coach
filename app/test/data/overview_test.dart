import 'package:cs2_coach/data/overview.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('world points map to radar pixels', () {
    final o = Overview.fromJson({
      'pos_x': -100,
      'pos_y': 200,
      'scale': 2,
      'lower_below': -5,
    });
    expect(o.toPixel(0, 0), (50.0, 100.0));
    expect(o.isLower(-10), isTrue);
    expect(o.isLower(0), isFalse);
    expect(const Overview(0, 0, 1).isLower(-99), isFalse);
  });
}
