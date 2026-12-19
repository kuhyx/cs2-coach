// kuhy, 2026-12-19: "If I review a specific round, why does it still appear
// instead of being shown as done?"
import 'package:cs2_coach/data/round_review.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:flutter_test/flutter_test.dart';

RoundReview _r(String match, int tick, int round, String note) =>
    RoundReview.fromJson({
      'match': match,
      'tick': tick,
      'round': round,
      'date': '2026-12-19',
      'note': note,
    });

void main() {
  test('reads a review, a missing round is 0', () {
    final r = RoundReview.fromJson({'match': 'm', 'tick': 5, 'note': 'x'});
    expect((r.match, r.tick, r.round, r.note), ('m', 5, 0, 'x'));
  });

  test('reviewOf: by tick, else by round of the same match, latest wins', () {
    final all = [
      _r('m', 100, 3, 'first'),
      _r('m', 100, 3, 'second'),
      _r('m', 0, 0, 'no round'),
      _r('other', 200, 4, 'elsewhere'),
    ];
    expect(reviewOf(all, 'm', 100, 9)!.note, 'second');
    // re-analysed: the flag's tick moved, its round did not
    expect(reviewOf(all, 'm', 150, 3)!.note, 'second');
    expect(reviewOf(all, 'm', 150, 4), isNull);
    expect(reviewOf(all, 'm', 5, 0), isNull);
    expect(reviewOf(all, 'other', 200, 1)!.note, 'elsewhere');
    expect(reviewOf(const [], 'm', 100, 3), isNull);
  });

  test('flaggedKeys: each moment once with its round', () {
    final m = MatchSummary({
      'flagged_rounds': [
        {'tick': 10, 'round': 1},
        {'tick': 10, 'round': 1},
        {'tick': 20, 'round': 2},
      ],
    });
    expect(m.flaggedKeys, [(10, 1), (20, 2)]);
  });
}
