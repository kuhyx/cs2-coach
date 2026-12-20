/// The changes made to each drill since he last played it, for him to rate
/// (kuhy, 2026-12-20: "I would like an option to see all changes implemented
/// since I last played the drill"); the coach's coach/changes.py.
library;

import 'package:cs2_coach/data/json.dart';

/// One change to a drill: kept unless he rates it down, which reverts it.
class ChangeItem {
  /// The change [sha] titled [title] from [date]; [rating] is 'down' once he
  /// rated it down, with its revert's [state] and why that [state] failed.
  const new({
    required this.sha,
    required this.title,
    required this.date,
    this.rating = '',
    this.state = '',
    this.why = '',
  });

  /// One change from the coach's JSON.
  factory fromJson(Map<String, dynamic> j) => ChangeItem(
    sha: str(j['sha']),
    title: str(j['title']),
    date: str(j['date']),
    rating: str(j['rating']),
    state: str(j['state']),
    why: str(j['why']),
  );

  /// The commit.
  final String sha;

  /// Its subject, shortened.
  final String title;

  /// When it shipped, "YYYY-MM-DD HH:MM".
  final String date;

  /// 'down' once he rated it down, else empty.
  final String rating;

  /// The revert of a down: reverting, live or failed.
  final String state;

  /// Why the revert failed.
  final String why;

  /// Whether he rated it down.
  bool get down => rating == 'down';

  /// A down's revert in words.
  String get revert => switch (state) {
    'live' => 'reverted, live',
    'failed' => 'failed: $why',
    _ => 'reverting…',
  };
}

/// One drill's changes since he last played it.
class DrillChanges {
  /// The [items] made since [since].
  const new({required this.since, required this.items});

  /// One drill's changes from the coach's JSON.
  factory fromJson(Map<String, dynamic> j) => DrillChanges(
    since: str(j['since']),
    items: [for (final i in objs(j['items'])) ChangeItem.fromJson(i)],
  );

  /// When his session before his last one started, "YYYY-MM-DD HH:MM".
  final String since;

  /// The changes, the rated-down ones with their revert's state.
  final List<ChangeItem> items;

  /// The ones still to rate.
  int get open => items.where((i) => !i.down).length;
}

/// The state's "changes": drill id -> its changes (empty for an older coach).
Map<String, DrillChanges> parseChanges(Object? v) => {
  for (final MapEntry(:key, :value) in obj(v).entries)
    key: DrillChanges.fromJson(obj(value)),
};
