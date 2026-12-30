/// What the lock (cs2-guard) says of today and the 6 days after it: its own
/// counts, never a second copy of its rules.
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/state.dart';

/// The lock's counts, by day (YYYY-MM-DD).
extension LockDays on CoachState {
  Map<String, int> _each(String count) => {
    for (final MapEntry(key: day, value: row) in lock.entries)
      if (row[count] is num) day: int0(row[count]),
  };

  /// Minutes still wanted for the day; a day not here owes nothing more.
  Map<String, int> get owed => _each('owed');

  /// Game minutes earlier weeks played beyond their hours, carried into the
  /// day's week.
  Map<String, int> get gamesCarry => _each('games_carry');

  /// Drill minutes still wanted from the day to its week's Sunday, the bank
  /// taken off.
  Map<String, int> get drillsLeft => _each('drills_left');

  /// The minutes the bank pays of today, once it owes nothing.
  int get bankPaid {
    final row = lock[today] ?? const {};
    if (int0(row['owed'], 1) != 0) return 0;
    return math.max(0, int0(row['asks']) - int0(row['minutes']));
  }
}
