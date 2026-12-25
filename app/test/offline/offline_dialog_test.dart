import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/screens/offline_dialog.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_player.dart';
import '../support/offline_kit.dart';

void main() {
  testWidgets('the banner says which copy shows and what waits; the dialog '
      'counts the phone and syncs', (tester) async {
    tester.view
      ..physicalSize = const Size(1400, 1200)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final coach = richCoach();
    final (store, sync) = phoneStore(coach, tempDisk());
    await tester.pumpWidget(CoachApp(store: store, player: FakePlayer.new));
    await store.refresh();
    await sync.run();
    await tester.pump();
    coach.down = true;
    await tester.tap(find.byTooltip('Refresh'));
    await tester.pump();
    expect(offlineText(store), contains('Showing the copy from 20'));
    await expectLater(
      store.act('rating', {'rating': 9000, 'date': '2026-12-16'}),
      throwsA(anything),
    );
    await tester.pump();
    expect(find.textContaining('1 waiting to send'), findsOneWidget);

    await tester.tap(find.byTooltip('Offline copy'));
    await tester.pumpAndSettle();
    expect(find.text('2 of 2'), findsOneWidget);
    expect(find.text('1'), findsWidgets);
    await tester.tap(find.byKey(const ValueKey('offline-mobile')));
    await tester.pump();
    expect(sync.mobileVideos, isTrue);
    coach.down = false;
    await tester.tap(find.byKey(const ValueKey('offline-sync')));
    await tester.pump();
    await tester.tap(find.text('Close'));
    await tester.pumpAndSettle();
    expect(find.byType(OfflineDialog), findsNothing);
    await tester.pumpWidget(const SizedBox());
  });

  test('no copy yet: only the reason', () {
    final (store, _) = phoneStore(richCoach(), tempDisk());
    store.error = 'down';
    expect(offlineText(store), 'Offline: down');
    store.errorStatus = 0;
    expect(offlineText(store), 'Offline: the coach is not reachable.');
  });
}
