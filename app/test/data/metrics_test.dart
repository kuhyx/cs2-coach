import 'package:cs2_coach/data/metrics.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fixtures.dart';

Plan _plan() => CoachState.fromJson(stateJson()).plan;

MatchSummary _m(Map<String, dynamic> raw) => MatchSummary(raw);

void main() {
  test('weaknesses: worst first, against the earlier window', () {
    final t = CoachState.fromJson(stateJson()).matchTargets;
    final ms = [
      _m({'adr': 60}),
      _m({'adr': 100, 'moving_first_shots_pct': 30}),
      _m({'adr': 70, 'moving_first_shots_pct': 'x'}),
    ];
    final w = weaknesses(ms, t, window: 2);
    expect(w.map((x) => x.key), ['moving_first_shots_pct', 'adr']);
    expect([w.first.value, w.first.before, w.first.gap], [30, null, 1]);
    expect([w.last.value, w.last.before], [85, 60]);
    expect(w.last.target.label, 'ADR');
    expect(mean(const []), isNull);
  });

  test('the expected rating between milestones', () {
    final p = _plan();
    expect(expectedRating(p, '2026-12-01'), 9000);
    expect(expectedRating(p, '2027-01-29'), 9989);
    expect(expectedRating(p, '2030-01-01'), 15000);
    expect(
      expectedRating(Plan.fromJson({'start_date': '2026-01-01'}), '2026-02-01'),
      0,
    );
  });

  test('map names', () {
    expect(mapCode('de_mirage'), 'MIR');
    expect(mapCode('cs_o'), 'O');
    expect(mapName('de_dust2'), 'Dust2');
    expect(mapName('de_'), 'de_');
  });
}
