/// The drills played on the phone alone, without CS2 (kuhy, 2026-12-29:
/// "figure out a way to drill them completely on the phone (without actually
/// playing cs2) also prepare 3 mobile only friendly drills").
library;

import 'package:material_ui/material_ui.dart';

/// One phone drill. The first three are the phone's own; the others are the
/// phone versions of planned drills, whose minutes count as that drill
/// (coach/phoneminutes.py ONLY and VERSIONS).
enum PhoneDrill {
  /// The money rules.
  economy(
    'phone_economy',
    'Economy',
    'What rounds, kills and guns are worth.',
    Icons.attach_money,
  ),

  /// Damage and falloff.
  damage(
    'phone_damage',
    'Damage and falloff',
    'What each gun does, and from how far.',
    Icons.my_location,
  ),

  /// The place names in English and Polish: the Callouts quiz.
  names(
    'phone_names',
    'Map names',
    'Every place in English and Polish.',
    Icons.place,
  ),

  /// Smoke lineups from memory.
  smokes(
    'smokes',
    'Smoke lineups',
    'The spot and the throw from memory.',
    Icons.cloud,
  ),

  /// Flash, molotov and HE lineups from memory.
  flashes(
    'flashes',
    'Flash, Molotov and HE lineups',
    'The spot and the throw from memory.',
    Icons.flash_on,
  ),

  /// Counter-strafe timing with two thumbs.
  strafe(
    'strafe',
    'Counter-strafe',
    'Stop with the opposite key, then shoot.',
    Icons.swap_horiz,
  );

  new(this.id, this.title, this.how, this.icon);

  /// The id the coach counts it under.
  final String id;

  /// Its name.
  final String title;

  /// What he does, in one sentence.
  final String how;

  /// Its icon.
  final IconData icon;

  /// The phone's own drills: what he plays here on the day of a drill that
  /// needs the game (kuhy, 2026-12-29: "just let user do the mobile only
  /// drills when on mobile").
  static const List<PhoneDrill> own = [economy, damage, names];

  /// The phone version of the planned drill [id], null when it has none
  /// (crosshair height, spray, peeks and deathmatch need the game).
  static PhoneDrill? versionOf(String id) =>
      values.where((d) => d.id == id).firstOrNull;
}
