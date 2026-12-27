import 'dart:convert';
import 'dart:io';

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/round_brief.dart';
import 'package:cs2_coach/data/round_review.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  // the coach's test builds the same brief from it (tests/test_phonereview.py)
  final cases = jsonDecode(
    File('../tests/fixtures/round_brief.json').readAsStringSync(),
  ) as Map<String, dynamic>;
  final reports = {
    for (final e in obj(cases['reports']).entries) e.key: obj(e.value),
  };
  final others = [
    for (final o in objs(cases['others'])) RoundReview.fromJson(o),
  ];

  test("the phone's brief is the coach's", () {
    final brief = roundBrief(obj(cases['review']), reports, others);
    expect(jsonDecode(jsonEncode(brief)), cases['brief']);
  });

  test('without the match or answers, and only the latest earlier ones', () {
    final many = [for (var i = 0; i < 20; i++) ...others];
    final brief = roundBrief({'match': 'gone', 'note': 'n'}, reports, many);
    expect(brief['flag'], isNull);
    expect(brief['guide'], isNull);
    expect(brief['match'], isNull);
    expect(brief['answers'], isNull);
    expect(brief['answers_note'], isNotNull);
    expect(brief['earlier'], hasLength(12));
    final short = localBrief(brief);
    expect(short['note'], 'n');
    expect(short.containsKey('earlier'), isFalse);
  });
}
