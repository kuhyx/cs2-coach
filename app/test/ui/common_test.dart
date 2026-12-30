import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/offline/outbox.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/harness.dart';

void main() {
  test('describes errors and numbers', () {
    expect(describe(const CoachApiException(409, 'busy')), contains('already'));
    expect(
      describe(const CoachApiException(409, 'busy', 'Molotov and HE lineups')),
      'A drill is already running: Molotov and HE lineups',
    );
    expect(
      describe(const CoachApiException(409, 'busy', '')),
      'A drill is already running',
    );
    expect(describe(const CoachApiException(0, 'offline')), 'offline');
    expect(describe(const CoachApiException(500, 'x')), contains('(x)'));
    expect(fmt(null), '–');
    expect(fmt(2), '2');
    expect(fmt(2.345, 2), '2.35');
    expect(fmt(9123.4, 0), '9123');
    // kuhy, 2026-12-30: "just ouse 1hr and 55m"
    expect(
      [
        for (final m in [0, 55, 60, 114.6, 515]) hm(m),
      ],
      ['0m', '55m', '1h', '1h 55m', '8h 35m'],
    );
  });

  testWidgets('runAction toasts success and shows failures', (tester) async {
    late BuildContext ctx;
    await tester.pumpWidget(
      host(
        Builder(
          builder: (c) {
            ctx = c;
            return const Section(
              'Title',
              trailing: Text('side'),
              children: [Text('body')],
            );
          },
        ),
      ),
    );
    expect(find.text('side'), findsOneWidget);
    expect(await runAction(ctx, () async {}, done: 'Yes'), isTrue);
    await tester.pump();
    expect(find.text('Yes'), findsOneWidget);
    expect(await runAction(ctx, () async {}), isTrue);
    expect(
      await runAction(
        ctx,
        () async => throw const CoachApiException(409, 'none'),
      ),
      isFalse,
    );
    await tester.pump();
    expect(find.text('No drill is running'), findsOneWidget);
    expect(
      await runAction(ctx, () async => throw const QueuedAction(), done: 'Yes'),
      isTrue,
    );
    await tester.pump();
    expect(find.textContaining('Saved on this phone'), findsOneWidget);
    expect(find.text('Yes'), findsNothing);
    await tester.pumpAndSettle(const Duration(seconds: 10));
  });

  testWidgets('askNumber saves, submits and cancels', (tester) async {
    late BuildContext ctx;
    await tester.pumpWidget(
      host(
        Builder(
          builder: (c) {
            ctx = c;
            return const SizedBox();
          },
        ),
      ),
    );
    var f = askNumber(ctx, title: 'T', label: 'L', hint: 'H', initial: 2);
    await tester.pumpAndSettle();
    expect(find.text('H'), findsOneWidget);
    expect(find.text('2'), findsOneWidget);
    await tester.enterText(find.byKey(const ValueKey('number')), '7.5');
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    expect(await f, 7.5);

    f = askNumber(ctx, title: 'T', label: 'L', initial: 2.5);
    await tester.pumpAndSettle();
    expect(find.text('2.5'), findsOneWidget);
    await tester.testTextInput.receiveAction(TextInputAction.done);
    await tester.pumpAndSettle();
    expect(await f, 2.5);

    f = askNumber(ctx, title: 'T', label: 'L');
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(await f, isNull);
  });
}
