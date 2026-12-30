import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/round_guide.dart';

/// One played match's report, without its heavy map data.
class MatchSummary {
  /// A match report [raw].
  const new(this.raw);

  /// Every metric as the coach sent it.
  final Map<String, dynamic> raw;

  /// Its id (the demo's name).
  String get id => str(raw['_id']);

  /// Its day.
  String get date => str(raw['_date']);

  /// The map.
  String get map => str(raw['map']);

  /// Rounds played.
  int get rounds => int0(raw['rounds']);

  /// Its length in minutes (coach/analyze.py), 0 when unknown.
  int get minutes => int0(raw['minutes']);

  /// [key] as a number, null when missing.
  double? metric(String key) => numOrNull(raw[key]);

  /// The verdict's one-line summary, '' when none.
  String get summary => str(obj(raw['verdict'])['summary']);

  /// What went well.
  List<String> get good => strs(obj(raw['verdict'])['good']);

  /// What went wrong: (text, drill id).
  List<(String, String)> get bad => [
    for (final b in objs(obj(raw['verdict'])['bad']))
      (str(b['text']), str(b['drill'])),
  ];

  /// Rounds worth a look: (round, place, why, the console command that
  /// jumps the demo there, such as `demo_gototick 12615`).
  List<(int, String, String, String)> get flagged => [
    for (final f in objs(raw['flagged_rounds']))
      (int0(f['round']), str(f['place']), str(f['why']), str(f['cmd'])),
  ];

  /// Each flagged round's guided review (coach/roundguide.py), null: none.
  List<RoundGuide?> get guides => [
    for (final f in objs(raw['flagged_rounds']))
      RoundGuide.fromJson(f['guide']),
  ];

  /// Each flagged moment once, as (tick, round): what a review is matched on.
  List<(int, int)> get flaggedKeys => {
    for (final f in objs(raw['flagged_rounds']))
      (int0(f['tick']), int0(f['round'])),
  }.toList();

  /// Where he died, most first.
  List<(String, int)> get deathPlaces {
    final out = [
      for (final MapEntry(:key, :value) in obj(raw['death_places']).entries)
        (key, int0(value)),
    ]..sort((a, b) => b.$2.compareTo(a.$2));
    return out;
  }
}
