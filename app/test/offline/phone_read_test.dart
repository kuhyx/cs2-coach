import 'dart:async';

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/data/round_prompt.g.dart';
import 'package:cs2_coach/offline/disk.dart';
import 'package:cs2_coach/offline/outbox.dart';
import 'package:cs2_coach/offline/phone_read.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:phone_claude/phone_claude.dart';
import 'package:phone_claude/testing.dart';

import '../support/fake_coach.dart';
import '../support/offline_kit.dart';

const _reading = <String, Object?>{
  'feedback': 'Good plan.',
  'read': 'Right.',
  'plan': 'Yes.',
  'corrections': <Object?>['wait'],
  'lessons': <Object?>['flash first'],
};

const _body = {
  'match': 'm1',
  'tick': 12615,
  'round': 2,
  'note': 'flash first',
  'seconds': 60,
  'date': '2026-12-16',
};

FakePhoneClaude _phone({PhoneAnswer? answer, PhoneClaudeException? error}) {
  final before = PhoneClaude.instance;
  addTearDown(() => PhoneClaude.instance = before);
  final phone = FakePhoneClaude(
    answer: answer ?? const PhoneAnswer(data: _reading),
    error: error,
  );
  PhoneClaude.instance = phone;
  return phone;
}

/// A store that has the coach's state, and the coach then gone.
Future<(FakeCoach, CoachStore, OfflineDisk)> _offline({
  bool closes = true,
}) async {
  final coach = FakeCoach();
  final disk = tempDisk();
  final store = CoachStore(coach.api, disk: disk);
  if (closes) addTearDown(store.dispose);
  await store.refresh();
  coach.down = true;
  return (coach, store, disk);
}

Future<void> _review(CoachStore store) async {
  await expectLater(store.act('review', _body), throwsA(isA<QueuedAction>()));
  await pumpEventQueue();
}

Map<String, dynamic> _sent(FakeCoach coach) =>
    coach.posts.singleWhere((p) => p.$1 == 'review').$2;

void main() {
  test('a reachable coach reads it: the phone is never asked', () async {
    final phone = _phone();
    final (coach, store, _) = await _offline();
    coach.down = false;
    await store.act('review', _body);
    expect(phone.asks, isEmpty);
    expect(_sent(coach).containsKey('read_by'), isFalse);
  });

  test('only a request that never arrived asks the phone', () async {
    final phone = _phone();
    final (coach, store, _) = await _offline();
    coach.down = false;
    coach.postReplies['review'] = (500, {'error': 'x'});
    await expectLater(store.act('review', _body), throwsA(anything));
    expect(phone.asks, isEmpty);
    coach.postReplies['review'] = (503, {'error': 'x'});
    await expectLater(
      coach.impatient.post('review', _body),
      throwsA(isA<CoachUnreached>()),
    );
  });

  test('read once on the phone, shown, and sent with the review', () async {
    final phone = _phone();
    final (coach, store, disk) = await _offline();
    await _review(store);
    final ask = phone.asks.single;
    expect(ask.effort, 'medium');
    expect(ask.tools, isEmpty);
    expect(ask.prompt, contains('flash first'));
    expect(ask.local!.prompt, isNot(contains('earlier')));
    final shown = store.roundReviews.last;
    expect(shown.feedback!.done, isTrue);
    expect(shown.feedback!.by, AnsweredBy.phoneClaude);
    // kept over a restart
    final kept = PhoneReads(Outbox(disk)).overlay(const []);
    expect(kept.single.feedback!.feedback, 'Good plan.');

    coach.down = false;
    await store.refresh();
    await store.refresh();
    expect(store.pending, 0);
    expect(_sent(coach)['read_by'], 'phoneClaude');
    expect((_sent(coach)['feedback'] as Map)['lessons'], ['flash first']);
    expect(store.roundReviews, isEmpty);
  });

  test("the small model's brief is cut to what it can read", () async {
    final phone = _phone();
    final (_, store, _) = await _offline();
    await expectLater(
      store.act('review', {..._body, 'note': 'n' * 5000}),
      throwsA(isA<QueuedAction>()),
    );
    await pumpEventQueue();
    expect(phone.asks.single.local!.prompt, hasLength(roundLocalChars));
  });

  test('the small model is named as itself', () async {
    _phone(
      answer: const PhoneAnswer(data: _reading, engine: 'local'),
    );
    final (_, store, _) = await _offline();
    await _review(store);
    expect(store.roundReviews.last.feedback!.by, AnsweredBy.phoneModel);
  });

  test('held while the phone reads, even when the coach is back', () async {
    final answer = Completer<PhoneAnswer>();
    _phone().onAsk = (_) => answer.future;
    final (coach, store, _) = await _offline();
    await _review(store);
    expect(store.roundReviews.last.feedback!.pending, isTrue);
    coach.down = false;
    await store.refresh();
    expect(store.pending, 1);
    expect(coach.posts, isEmpty);
    answer.complete(const PhoneAnswer(data: _reading));
    await pumpEventQueue();
    expect(store.pending, 0);
    expect(_sent(coach)['read_by'], 'phoneClaude');
  });

  test("after a restart the phone's question is stopped first", () async {
    final answer = Completer<PhoneAnswer>();
    final phone = _phone()..onAsk = (_) => answer.future;
    final (coach, store, disk) = await _offline();
    await _review(store);
    coach.down = false;
    // the app started again: nothing holds the review
    await Outbox(disk).flush(coach.api);
    expect(phone.cancelled, [phone.asks.single.id]);
    expect(_sent(coach).containsKey('phone_ask'), isFalse);
  });

  for (final (name, phone) in [
    ('a limit', () => _phone(error: const PhoneClaudeException('limit'))),
    ('half a reading', () => _phone(answer: const PhoneAnswer(data: {}))),
  ]) {
    test('$name: said plainly, and the PC reads it', () async {
      final fake = phone();
      // status answers, only the ask fails
      if (fake.error case final error?) {
        fake
          ..error = null
          ..onAsk = (_) => throw error;
      }
      final (coach, store, _) = await _offline();
      await _review(store);
      final feedback = store.roundReviews.last.feedback!;
      expect(feedback.status, 'failed');
      expect(feedback.why, contains('The PC reads it'));
      coach.down = false;
      await store.refresh();
      expect(_sent(coach).containsKey('read_by'), isFalse);
      expect(_sent(coach).containsKey('phone_ask'), isFalse);
    });
  }

  test('after a restart, still offline, the question is joined', () async {
    final first = Completer<PhoneAnswer>();
    final phone = _phone()..onAsk = (_) => first.future;
    final (coach, store, disk) = await _offline(closes: false);
    await _review(store);
    store.dispose();
    // the app started again: it shows what it kept, the coach is still gone
    final again = Completer<PhoneAnswer>();
    phone.onAsk = (_) => again.future;
    final next = CoachStore(coach.api, disk: disk);
    addTearDown(next.dispose);
    next.restore();
    await next.refresh();
    await next.refresh();
    expect(phone.asks, hasLength(2));
    expect(phone.asks.last.id, phone.asks.first.id);
    expect(next.roundReviews.last.feedback!.pending, isTrue);
    again.complete(const PhoneAnswer(data: _reading));
    await pumpEventQueue();
    expect(next.roundReviews.last.feedback!.done, isTrue);
  });

  test('without claude-phone nothing shows', () async {
    _phone(
      error: const PhoneClaudeException(PhoneClaudeException.notInstalled),
    );
    final (coach, store, _) = await _offline();
    await _review(store);
    expect(store.roundReviews, isEmpty);
    coach.down = false;
    await store.refresh();
    expect(_sent(coach).containsKey('read_by'), isFalse);
  });

  test('every code has plain words', () {
    for (final code in [
      'limit',
      'not_set_up',
      'not_logged_in',
      'offline',
      'no_local_model',
      'not_allowed',
      'busy_update',
      'model_error',
      'timeout',
      'disconnected',
    ]) {
      expect(phoneFailure(code), startsWith('Not read on the phone: '));
    }
    for (final code in ['not_set_up', 'not_logged_in', 'no_local_model']) {
      expect(phoneFailure(code), contains('open claude-phone'));
    }
  });
}
