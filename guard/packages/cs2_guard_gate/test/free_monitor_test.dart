import 'package:cs2_guard_gate/src/gate_program.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support.dart';

void main() {
  test('the strip never lies over CS2', () {
    final main = monitorOf(1920, 1080);
    final second = monitorOf(1920, 1080, left: 1920);
    expect(freeMonitor([main, second], null), second);
    expect(freeMonitor([main, second], second.area), main);
    expect(freeMonitor([main], main.area), isNull);
    expect(freeMonitor([main], null), main);
  });
}
