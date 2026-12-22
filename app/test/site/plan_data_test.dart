import 'dart:convert';
import 'dart:io';

import 'package:cs2_coach/site/plan_data.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('the built-in plan is drills/ as it is now', () {
    Map<String, dynamic> read(String path) =>
        jsonDecode(File('../drills/$path').readAsStringSync())
            as Map<String, dynamic>;
    final plan = read('drills.json');
    plan['drills'] = [
      for (final d in plan['drills'] as List<dynamic>)
        d is String ? read('drill/$d.json') : d,
    ];
    expect(jsonDecode(planJson), plan);
  });
}
