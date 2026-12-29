/// The nade book as the phone asks it (/api/lineups, coach/phonelineups.py):
/// which lineup next, and the answers to pick from.
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/phone/phone_store.dart';

/// A place on the radar, in 1024 px pixels.
typedef Px = (double, double);

/// How far [a] is from [b].
double apart(Px a, Px b) =>
    math.sqrt(math.pow(a.$1 - b.$1, 2) + math.pow(a.$2 - b.$2, 2));

Px _px(Object? v) =>
    v is List && v.length >= 2 ? (num0(v[0]), num0(v[1])) : (0, 0);

/// One lineup.
class Lineup {
  /// Reads one row.
  new(Map<String, dynamic> json)
    : id = str(json['id']),
      nade = str(json['nade']),
      side = str(json['side']),
      name = str(json['name']),
      how = str(json['how']),
      thrown = int0(json['thrown']),
      pos = _px(json['pos']),
      land = _px(json['land']),
      posLower = json['pos_lower'] == true,
      landLower = json['land_lower'] == true;

  /// Two lineups that land this close are the same throw to him.
  static const _same = 25.0;

  /// Its id in the book.
  final String id;

  /// smokegrenade, flashbang, molotov or hegrenade.
  final String nade;

  /// T or CT.
  final String side;

  /// Its name, which often says where he stands.
  final String name;

  /// How it is thrown, such as "stand still, jumpthrow".
  final String how;

  /// How often he has thrown it.
  final int thrown;

  /// Where he stands.
  final Px pos;

  /// Where it lands.
  final Px land;

  /// Whether he stands on the lower floor.
  final bool posLower;

  /// Whether it lands on the lower floor.
  final bool landLower;

  /// Its name without the place he stands at.
  String get target =>
      name.split(RegExp(r'\s+from\s', caseSensitive: false)).first.trim();

  /// Whether [o] lands in the same place, for the same side.
  bool lands(Lineup o) =>
      nade == o.nade &&
      side == o.side &&
      landLower == o.landLower &&
      apart(land, o.land) <= _same;
}

/// The lineups of one drill: the smokes, or the flashes, molotovs and HEs.
class LineupBook {
  /// [drill]'s lineups of /api/lineups' [maps].
  new(Map<String, dynamic> maps, PhoneDrill drill)
    : _maps = {
        for (final e in maps.entries)
          if ([
                for (final r in objs(e.value))
                  if ((r['nade'] == 'smokegrenade') ==
                      (drill == PhoneDrill.smokes))
                    Lineup(r),
              ]
              case final rows when rows.isNotEmpty)
            e.key: rows,
      };

  /// How far from where he stands a tap is still right.
  static const slack = 48.0;
  static const _dots = 80.0;
  static const _hows = [
    'jumpthrow',
    'stand still, left click',
    'stand still, throw, left+right click',
    'crouch, throw',
  ];

  final Map<String, List<Lineup>> _maps;

  /// Its maps, the one he throws on most first.
  late final List<String> maps = [..._maps.keys]
    ..sort((a, b) => _thrown(b).compareTo(_thrown(a)));

  int _thrown(String map) => _maps[map]!.fold(0, (n, l) => n + l.thrown);

  /// The lineup to ask on [map] at [now]: one due again, else a new one,
  /// else the one due soonest; never [last] while there is another.
  Lineup next(String map, PhoneCards cards, double now, {Lineup? last}) {
    final rows = _maps[map]!;
    final all = rows.length > 1
        ? [...rows.where((l) => l.id != last?.id)]
        : rows;
    double due(Lineup l) => cards.due(l.id) ?? now;
    return all.reduce((a, b) => due(b) < due(a) ? b : a);
  }

  /// [l]'s place and up to three others on its floor to pick from, each well
  /// apart, none from which the same throw is made.
  List<Lineup> stands(String map, Lineup l, math.Random rng) {
    final out = [l];
    for (final o in [..._maps[map]!]..shuffle(rng)) {
      if (out.length < 4 &&
          o.posLower == l.posLower &&
          !o.lands(l) &&
          out.every((d) => apart(d.pos, o.pos) >= _dots)) {
        out.add(o);
      }
    }
    return out..shuffle(rng);
  }

  /// The lineup that lands as [l] does and is thrown from ([x], [y]), the
  /// nearest one; null when none is.
  Lineup? from(String map, Lineup l, double x, double y) {
    final near = [
      for (final o in _maps[map]!)
        if (o.posLower == l.posLower &&
            o.lands(l) &&
            apart(o.pos, (x, y)) <= slack)
          o,
    ]..sort((a, b) => apart(a.pos, (x, y)).compareTo(apart(b.pos, (x, y))));
    return near.firstOrNull;
  }

  /// [l]'s throw and three others, those of its map first.
  List<String> hows(String map, Lineup l, math.Random rng) {
    final others = {
      ...[for (final o in _maps[map]!) o.how]..shuffle(rng),
      ..._hows,
    }..remove(l.how);
    return [l.how, ...others.take(3)]..sort();
  }
}
