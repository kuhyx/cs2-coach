import 'dart:convert';
import 'dart:math' as math;

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/replay.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/phone/damage.dart';
import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/phone/economy.dart';
import 'package:cs2_coach/phone/lineups.dart';
import 'package:cs2_coach/phone/phone_store.dart';
import 'package:cs2_coach/site/sandbox_map.dart';
import 'package:cs2_coach/site/site_coach.dart';
import 'package:cs2_coach/site/site_phone.dart';
import 'package:cs2_coach/site/verdict.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late String? saved;
  late DateTime clock;

  SiteCoach coach() => SiteCoach(
    read: () => saved,
    write: (text) => saved = text,
    now: () => clock,
  );
  CoachApi api(SiteCoach c) => CoachApi(
    const CoachConfig(baseUrl: 'https://page.invalid', token: 'page'),
    client: c.client,
  );
  Future<CoachState> state(SiteCoach c) async =>
      CoachState.fromJson(await api(c).getJson('/api/app/state'));
  Future<void> fails(SiteCoach c, String action, Map<String, Object?> body) =>
      expectLater(api(c).post(action, body), throwsA(isA<CoachApiException>()));

  setUp(() {
    saved = null;
    clock = DateTime(2026, 3, 10, 12);
  });

  test('a first visit shows the invented sample', () async {
    final s = await state(coach());
    expect(s.sessions, isNotEmpty);
    expect(s.matches, hasLength(4));
  });

  test('the untouched sample takes every kind of entry', () async {
    // nothing is read back from storage first: a first visit, then a reset
    for (final c in [coach(), coach()..reset()]) {
      final before = await state(c);
      await api(c).post('start', {'drill': 'flow'});
      await api(c).post('finish', {'value': 70});
      await api(c).post('rating', {'date': '2026-03-10', 'rating': 9000});
      await api(c).post('review', {'match': 'm', 'round': 1});
      final after = await state(c);
      expect(after.sessions, hasLength(before.sessions.length + 1));
      expect(after.ratings, hasLength(before.ratings.length + 1));
      saved = null;
    }
  });

  test('a drill is timed, scored and kept', () async {
    final c = coach()..clear();
    await fails(c, 'finish', {'value': 1});
    await fails(c, 'start', {'drill': 'nothing'});
    await api(c).post('start', {'drill': 'flow', 'day': 1});
    await fails(c, 'start', {'drill': 'flow'});
    await fails(c, 'finish', {'value': 'x'});
    clock = clock.add(const Duration(minutes: 20));
    expect((await state(c)).active, isNotNull);
    await api(c).post('finish', {'value': 55});
    expect((await state(c)).sessions.single.value, 55);
    await api(c).post('start', {'drill': 'flow'});
    await api(c).post('abort', {});
    expect((await state(c)).active, isNull);
    // the visit after keeps it
    expect((await state(coach())).sessions, hasLength(1));
  });

  test('an impossible rating is refused', () async {
    final c = coach()..clear();
    for (final Object rating in [83909100, -1, 'x']) {
      await fails(c, 'rating', {'date': '2026-03-10', 'rating': rating});
    }
    expect((await state(c)).ratings, isEmpty);
  });

  test('ratings, reviews, settings, callouts and deletion', () async {
    final c = coach()..clear();
    await api(c).post('rating', {'date': '2026-03-10', 'rating': 9000});
    await api(c).post('review', {'match': 'm', 'tick': 1, 'round': 2});
    await api(c).post('settings', {'start_date': '2026-03-01'});
    await api(c).post('settings', {'week': '1', 'week_drills_h': 4});
    expect(saved, contains('"h":4'));
    await api(c).post('settings', {'week': '1'});
    expect(saved, isNot(contains('"h":4')));
    await api(c).post('callout', {
      'place': 'Middle',
      'right': true,
      'at': clock.millisecondsSinceEpoch / 1000,
    });
    final maps = await api(c).getJson('/api/callouts');
    expect((maps['maps'] as List).single, containsPair('map', sandboxMap));
    final quiz = await api(c).getJson('/api/callouts/$sandboxMap');
    expect(quiz['places'], hasLength(sandboxPlaces.length));
    await fails(c, 'delete', {'kind': 'rating', 'index': 4});
    await api(c).post('delete', {'kind': 'rating', 'index': 0});
    expect((await state(c)).ratings, isEmpty);
    await api(c).post('phone', {'drill': 'phone_economy', 'right': true});
    await fails(c, 'ingest', {});
  });

  test('the drills without CS2 have their numbers and lineups', () async {
    final facts = await api(coach()).getJson('/api/gamefacts');
    final eco = Economy(facts, math.Random(1));
    expect(eco.lossBonus(1), 1900);
    expect(Damage(facts, math.Random(1)).ask().choices, isNotEmpty);
    final maps = obj((await api(coach()).getJson('/api/lineups'))['maps']);
    for (final d in [PhoneDrill.smokes, PhoneDrill.flashes]) {
      final book = LineupBook(maps, d);
      expect(book.maps, [sandboxMap]);
      final l = book.next(sandboxMap, PhoneCards(null), 0);
      expect(book.stands(sandboxMap, l, math.Random(1)).length, 4);
    }
    expect(sandboxPolish.keys, sandboxPlaces.keys);
  });

  test('the sample map and its replays', () async {
    final c = coach();
    final radar = await api(c).getJson('/api/radar');
    expect(radar.keys, [sandboxMap]);
    final png = await api(c).getBytes('/api/radar/$sandboxMap.png');
    expect(png.take(4), [137, 80, 78, 71]);
    final replay = Replay.fromJson(
      await api(c).getJson('/api/replay/sample-0'),
    );
    expect(replay.rounds, hasLength(3));
    for (final path in ['/api/replay/sample-9', '/api/replay/x', '/api/no']) {
      await expectLater(
        api(c).getJson(path),
        throwsA(isA<CoachApiException>()),
      );
    }
  });

  test('a match report is imported once, without the map data', () async {
    final c = coach()..clear();
    for (final bad in ['nope', '[]', '{"map": "de_x"}']) {
      expect(() => c.addMatch('a.json', bad, clock), throwsFormatException);
    }
    final report = jsonEncode({
      'map': 'de_sandbox',
      'rounds': 20,
      'kills': 10,
      'deaths': 12,
      'paths': [1],
    });
    c
      ..addMatch('my game.json', report, clock)
      ..addMatch('my game.json', report, clock);
    final matches = (await state(c)).matches;
    expect(matches.single.id, 'my_game');
    expect(saved, isNot(contains('paths')));
  });

  test('backup, restore, start empty and the sample', () async {
    final c = coach();
    final backup = c.export();
    c.clear();
    expect((await state(c)).matches, isEmpty);
    c.restore(backup);
    expect((await state(c)).matches, hasLength(4));
    expect(() => c.restore('{}'), throwsFormatException);
    c
      ..clear()
      ..reset();
    expect((await state(c)).matches, hasLength(4));
    for (final broken in ['{', '[]']) {
      saved = broken;
      expect((await state(coach())).matches, hasLength(4));
    }
  });

  test('a verdict names the leaks', () {
    final clean = verdict({
      'map': 'de_sandbox',
      'hs_pct': 50,
      'adr': 90,
      'kills': 20,
      'deaths': 10,
    });
    expect(clean['summary'], contains('no big leak'));
    expect(clean['good'], hasLength(2));
    final one = verdict({'hs_pct': 50, 'moving_first_shots_pct': 40});
    expect(one['summary'], contains("Your aim isn't the problem"));
    final all = verdict({
      'moving_first_shots_pct': 40,
      'opening_win': 1,
      'opening_loss': 4,
      'opening_win_pct': 20,
      'untraded_deaths_with_team': 5,
      'util_dmg_per_round': 1,
      'enemies_flashed_per_round': 0.1,
      'death_places': {'Middle': 3, 'A Site': 5, 'Yard': 1},
    });
    expect(all['bad'], hasLength(5));
    expect(all['summary'], contains(' and '));
  });
}
