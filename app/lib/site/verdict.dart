/// One match in plain words (coach/verdict.py and coach/report.py's targets),
/// for the reports a visitor imports.
library;

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/metrics.dart';

/// metric -> (target, higher is better, label), as coach/report.py's TARGETS.
const Map<String, (double, bool, String)> matchTargets = {
  'moving_first_shots_pct': (
    15,
    false,
    'First shots fired while moving (counter-strafe)',
  ),
  'deaths_traded_pct': (45, true, 'Your deaths that got traded'),
  'untraded_deaths_with_team': (
    2,
    false,
    'Untraded deaths next to the team (per match)',
  ),
  'opening_win_pct': (50, true, 'Opening duels won'),
  'adr': (80, true, 'ADR'),
  'hs_pct': (40, true, 'Headshot %'),
  'util_dmg_per_round': (6, true, 'Utility damage / round'),
  'enemies_flashed_per_round': (0.35, true, 'Enemies flashed / round'),
};

/// As coach/report.py's INPUT_TARGETS.
const Map<String, (double, bool, String)> inputTargets = {
  'moving_pct': (10, false, 'Practice: first shots with a move key held'),
  'counter_of_moving_stops_pct': (
    60,
    true,
    'Practice: stops done with a counter-strafe',
  ),
};

/// The `verdict` of a match report: summary, good, bad.
Map<String, Object> verdict(Map<String, dynamic> m) {
  bool? ok(String key) {
    final v = numOrNull(m[key]);
    if (v == null) return null;
    final (target, higher, _) = matchTargets[key]!;
    return higher ? v >= target : v <= target;
  }

  String n(String key, [int digits = 0]) =>
      num0(m[key]).toStringAsFixed(digits);
  final good = <String>[
    if (ok('hs_pct') ?? false)
      'Headshots ${n('hs_pct')}%: your aim at the head is good.',
    if (ok('adr') ?? false) 'ADR ${n('adr')}: solid damage.',
  ];
  final bad = <Map<String, String>>[];
  final short = <String>[];
  void add(String text, String drill, String part) {
    bad.add({'text': text, 'drill': drill});
    short.add(part);
  }

  if (ok('moving_first_shots_pct') == false) {
    add(
      '${n('moving_first_shots_pct')}% of your first shots were fired while '
          'still moving (target 15% or less). Stop, then shoot.',
      'strafe',
      'shooting while still moving',
    );
  }
  if (int0(m['opening_win']) + int0(m['opening_loss']) >= 3 &&
      ok('opening_win_pct') == false) {
    add(
      'Opening duels: ${int0(m['opening_win'])} won, '
          '${int0(m['opening_loss'])} lost. '
          'You start those rounds a player down.',
      'peeks',
      'losing the first duel',
    );
  }
  if (ok('untraded_deaths_with_team') == false) {
    add(
      '${int0(m['untraded_deaths_with_team'])} deaths nobody traded back '
          '(${n('deaths_traded_pct')}% of your deaths were traded). '
          'Peek with a teammate close enough to trade.',
      'timings',
      'dying alone',
    );
  }
  if (ok('util_dmg_per_round') == false &&
      ok('enemies_flashed_per_round') == false) {
    add(
      'Utility damage ${n('util_dmg_per_round')} per round, '
          '${n('enemies_flashed_per_round', 2)} enemies flashed per round. '
          'Throw a flash or a molly before you peek.',
      'flashes',
      'not using utility',
    );
  }
  final places = obj(m['death_places']).entries.toList()
    ..sort((a, b) => num0(b.value).compareTo(num0(a.value)));
  if (places.isNotEmpty) {
    final where = places
        .take(2)
        .map((p) => '${p.key} ${int0(p.value)}x')
        .join(', ');
    bad.add({
      'text': 'You died most at $where. The peek drill rebuilds these spots.',
      'drill': 'peeks',
    });
  }
  final score =
      '${mapName(str(m['map']))}, ${int0(m['kills'])}-${int0(m['deaths'])}';
  final String summary;
  if (short.isEmpty) {
    summary = '$score: no big leak against the targets. Keep the drills going.';
  } else {
    final lead = (ok('hs_pct') ?? false) ? "Your aim isn't the problem. " : '';
    final parts = short.length == 1
        ? short.single
        : '${short.sublist(0, short.length - 1).join(', ')} and ${short.last}';
    summary = '$score: ${lead}You lose rounds by $parts.';
  }
  return {'summary': summary, 'good': good, 'bad': bad};
}
