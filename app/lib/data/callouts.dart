/// The callouts trainer's data (coach/calloutquiz.py): the maps with the
/// names kuhy knows, and one map's names with their outlines on the radar.
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/json.dart';

/// How far outside a place's outline a tap still hits it, in radar pixels.
const tapSlack = 16.0;

/// One map in the list: its names known of all and due now.
class CalloutMap {
  /// Map [map] with [known] of [total] names known, [due] to ask again.
  const new(this.map, this.total, this.known, this.due, {this.rev = ''});

  /// Reads one row of /api/callouts.
  factory fromJson(Map<String, dynamic> json) => CalloutMap(
    str(json['map']),
    int0(json['total']),
    int0(json['known']),
    int0(json['due']),
    rev: str(json['rev']),
  );

  /// The map, such as de_mirage.
  final String map;

  /// Its names.
  final int total;

  /// The names he knows.
  final int known;

  /// The names to ask again now.
  final int due;

  /// Changes with every name or answer: a kept quiz of another rev is old.
  final String rev;

  /// These counts as the kept [quiz] has them at [now] (epoch seconds).
  CalloutMap counted(Map<String, dynamic> quiz, double now) {
    final places = objs(quiz['places']);
    final knownAt = int0(quiz['known_at'], 2);
    return CalloutMap(
      map,
      places.length,
      places.where((p) => int0(p['box']) >= knownAt).length,
      places.where((p) => p['due'] is num && num0(p['due']) <= now).length,
      rev: rev,
    );
  }
}

/// /api/callouts' maps, the ones he plays most first.
List<CalloutMap> calloutMaps(Map<String, dynamic> json) => [
  for (final m in objs(json['maps'])) CalloutMap.fromJson(m),
];

/// One outline of a place on the radar, in 1024 px image pixels.
class CalloutPoly {
  /// The outline [points], on the lower floor's radar when [lower].
  const new(this.points, {this.lower = false});

  /// Reads {lower, pts: [[x, y], ...]}.
  factory fromJson(Map<String, dynamic> json) => CalloutPoly([
    for (final p in json['pts'] is List ? json['pts'] as List : const [])
      if (p is List && p.length >= 2) (num0(p[0]), num0(p[1])),
  ], lower: json['lower'] == true);

  /// The corners, in order.
  final List<(double, double)> points;

  /// Whether it is on the lower floor's radar.
  final bool lower;

  /// Whether ([x], [y]) is inside (even-odd rule).
  bool contains(double x, double y) {
    var inside = false;
    for (var i = 0, j = points.length - 1; i < points.length; j = i++) {
      final (xi, yi) = points[i];
      final (xj, yj) = points[j];
      if ((yi > y) != (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) {
        inside = !inside;
      }
    }
    return inside;
  }

  /// How far ([x], [y]) is from the nearest edge.
  double distance(double x, double y) {
    var best = double.infinity;
    for (var i = 0, j = points.length - 1; i < points.length; j = i++) {
      final (ax, ay) = points[j];
      final (bx, by) = points[i];
      final (dx, dy) = (bx - ax, by - ay);
      final len = dx * dx + dy * dy;
      final t = len == 0
          ? 0.0
          : (((x - ax) * dx + (y - ay) * dy) / len).clamp(0.0, 1.0);
      final (px, py) = (ax + t * dx - x, ay + t * dy - y);
      best = math.min(best, math.sqrt(px * px + py * py));
    }
    return best;
  }
}

/// One name on a map: what the game calls it, where it is, how he does.
class Callout {
  /// Place [place] shown as [name], [pl] in Polish, drawn by [polys], in box
  /// [box].
  const new(this.place, this.name, this.polys, {this.box = 0, this.pl = ''});

  /// Reads one place of /api/callouts/<map>.
  factory fromJson(Map<String, dynamic> json) => Callout(
    str(json['place']),
    str(json['name']),
    [for (final p in objs(json['polys'])) CalloutPoly.fromJson(p)]
      ..removeWhere((p) => p.points.length < 3),
    box: int0(json['box']),
    pl: str(json['pl']),
  );

  /// The game's place, such as LongA.
  final String place;

  /// Its name in words, such as Long A.
  final String name;

  /// Its name in the Polish game, empty without one.
  final String pl;

  /// Its name in Polish when [polish] and it has one, else in English.
  String named({required bool polish}) => polish && pl.isNotEmpty ? pl : name;

  /// Both names, one when they are the same.
  String get both => pl.isEmpty || pl == name ? name : '$name · $pl';

  /// Its outlines.
  final List<CalloutPoly> polys;

  /// Its box: 0 is new or missed, each right answer one up.
  final int box;

  /// Whether it is shown on the lower floor's radar.
  bool get lower => polys.isNotEmpty && polys.first.lower;

  /// The outlines on the floor it is shown on.
  List<CalloutPoly> get shown => [
    for (final p in polys)
      if (p.lower == lower) p,
  ];

  /// Whether a tap at ([x], [y]) hits it: inside, or within [tapSlack].
  bool near(double x, double y) =>
      shown.any((p) => p.contains(x, y) || p.distance(x, y) <= tapSlack);
}

/// One map's names in quiz order.
class CalloutQuiz {
  /// The names [places] of [map]; known from box [knownAt].
  const new(this.map, this.places, {this.knownAt = 2});

  /// Reads /api/callouts/<map>; places without an outline are left out.
  factory fromJson(Map<String, dynamic> json) => CalloutQuiz(
    str(json['map']),
    [for (final p in objs(json['places'])) Callout.fromJson(p)]
      ..removeWhere((c) => c.polys.isEmpty),
    knownAt: int0(json['known_at'], 2),
  );

  /// The map, such as de_mirage.
  final String map;

  /// Its names, the one to ask first first.
  final List<Callout> places;

  /// The box from which a name is known.
  final int knownAt;

  /// How many names he knows.
  int get known => places.where((c) => c.box >= knownAt).length;

  /// Whether any name is on the lower floor's radar.
  bool get hasLower => places.any((c) => c.lower);

  /// The name to ask now: the first that is not [last] (just asked).
  Callout? next(String? last) {
    for (final c in places) {
      if (c.place != last) return c;
    }
    return places.isEmpty ? null : places.first;
  }

  /// [c]'s name and up to three other names, in Polish when [polish],
  /// shuffled by [rng].
  List<String> choices(Callout c, math.Random rng, {bool polish = false}) {
    final right = c.named(polish: polish);
    final others = {
      for (final o in places)
        if (o.named(polish: polish) != right) o.named(polish: polish),
    }.toList()..shuffle(rng);
    return [right, ...others.take(3)]..shuffle(rng);
  }

  /// Whether a tap at ([x], [y]) hits [c], or another place of its floor
  /// with the same name.
  bool hits(Callout c, double x, double y, {bool polish = false}) => places.any(
    (o) =>
        o.lower == c.lower &&
        o.named(polish: polish) == c.named(polish: polish) &&
        o.near(x, y),
  );

  /// The name a tap at ([x], [y]) on the [lower] floor hits, if any.
  Callout? at(double x, double y, {required bool lower}) {
    for (final c in places) {
      if (c.lower == lower && c.shown.any((p) => p.contains(x, y))) return c;
    }
    return null;
  }
}

/// [quiz] (the coach's JSON) with its names in quiz order at [now] (epoch
/// seconds), as coach.calloutquiz orders them: due ones first (the longest
/// waiting first), then new ones (the most met first), then the rest.
Map<String, dynamic> ordered(Map<String, dynamic> quiz, double now) {
  (int, double, String) key(Map<String, dynamic> p) {
    final name = str(p['name']).toLowerCase();
    final due = numOrNull(p['due']);
    if (due == null) return (1, -num0(p['seen']), name);
    return (due <= now ? 0 : 2, due, name);
  }

  int compare(Map<String, dynamic> a, Map<String, dynamic> b) {
    final (x, y) = (key(a), key(b));
    if (x.$1 != y.$1) return x.$1.compareTo(y.$1);
    if (x.$2 != y.$2) return x.$2.compareTo(y.$2);
    return x.$3.compareTo(y.$3);
  }

  return {...quiz, 'places': objs(quiz['places'])..sort(compare)};
}

/// [quiz] after an answer about [place] given at [at] (epoch seconds), scored
/// by coach.calloutquiz's rule, so names answered with the coach out of reach
/// move on as they will on the PC.
Map<String, dynamic> answered(
  Map<String, dynamic> quiz,
  String place, {
  required bool right,
  required double at,
}) {
  final intervals = [
    if (quiz['intervals'] case final List<dynamic> l)
      for (final v in l) num0(v),
  ];
  Map<String, dynamic> score(Map<String, dynamic> p) {
    final box = int0(p['box']);
    final due = numOrNull(p['due']);
    final rights = int0(p['right']) + 1;
    // asked again before it was due: counted, no step up
    if (right && due != null && due > at) return {...p, 'right': rights};
    if (right) {
      final away = intervals.isEmpty
          ? 0.0
          : intervals[math.min(box, intervals.length - 1)];
      return {
        ...p,
        'box': box + 1,
        'due': at + away,
        'known': box + 1 >= int0(quiz['known_at'], 2),
        'right': rights,
      };
    }
    return {
      ...p,
      'box': 0,
      'due': at + num0(quiz['miss_s']),
      'known': false,
      'wrong': int0(p['wrong']) + 1,
    };
  }

  final places = [
    for (final p in objs(quiz['places']))
      if (str(p['place']) == place) score(p) else p,
  ];
  final answers = places.fold(
    0,
    (n, p) => n + int0(p['right']) + int0(p['wrong']),
  );
  return ordered({
    ...quiz,
    'places': places,
    'rev': '${places.length}-$answers-pl',
  }, at);
}
