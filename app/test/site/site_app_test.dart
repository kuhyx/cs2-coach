/// The browser version as a visitor uses it. Run with
/// `--dart-define=SITE_APP=true` (tools/app_coverage.sh does).
library;

import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/main.dart' as app;
import 'package:cs2_coach/site/data_dialog.dart';
import 'package:cs2_coach/site/files.dart';
import 'package:cs2_coach/site_app.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/harness.dart';

void main() {
  testWidgets('no browser, no files', (tester) async {
    expect(await pickFile(), isNull);
    downloadText('a.json', '{}');
  });

  testWidgets(
    'the site app: sample, drill timer, data sheet and import',
    skip: !siteApp,
    (tester) async {
      tester.view.physicalSize = const Size(400, 2400);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      SharedPreferences.setMockInitialValues({});
      await app.main();
      await tester.pump();
      final coachApp = tester.widget<CoachApp>(find.byType(CoachApp));
      final store = coachApp.store;
      expect(coachApp.player, throwsUnsupportedError);
      await tester.pumpAndSettle();
      expect(find.text('Reviews'), findsNothing);

      Future<void> open(String item) async {
        await tester.tap(find.byKey(const ValueKey('site-data')));
        await tester.pumpAndSettle();
        await tester.tap(find.text(item));
        await settle(tester);
      }

      PickedFile file(String text) =>
          (name: 'match.json', text: text, modified: DateTime(2026, 3, 10));

      String? downloaded;
      saver = (name, text) => downloaded = text;
      await open('Download a backup');
      expect(downloaded, contains('sessions'));

      await open('Start empty');
      await tester.tap(find.text('Start empty').last);
      await settle(tester);
      expect(store.state!.matches, isEmpty);

      // a cancelled pick changes nothing, a wrong file says why
      picker = () async => null;
      await open('Import a match report');
      await open('Restore a backup');
      picker = () async => file('{}');
      await open('Import a match report');
      await open('Restore a backup');
      expect(store.state!.matches, isEmpty);

      picker = () async => file('{"map": "de_sandbox", "rounds": 9}');
      await open('Import a match report');
      expect(store.state!.matches, hasLength(1));
      picker = () async => file(downloaded!);
      await open('Restore a backup');
      expect(store.state!.matches, hasLength(4));

      await open('Load the sample');
      await tester.tap(find.text('Load it'));
      await settle(tester);

      await tester.tap(find.text('Matches'));
      await tester.pumpAndSettle();
      picker = () async => null;
      await tester.tap(find.text('Import a match (JSON)'));
      await settle(tester);

      // a flagged round of a sample match is reviewed, then a drill started
      await tester.tap(find.byType(ListTile).first);
      await settle(tester);
      await tester.tap(find.text('Rounds'));
      await settle(tester);
      await tester.tap(
        find.ancestor(
          of: find.byKey(const ValueKey('map-0')).first,
          matching: find.byType(ListTile),
        ),
      );
      // the replay's map is drawn in real time, so nothing "settles" here
      Future<void> frames() async {
        for (var i = 0; i < 5; i++) {
          await tester.runAsync(
            () => Future<void>.delayed(const Duration(milliseconds: 50)),
          );
          await tester.pump(const Duration(milliseconds: 500));
        }
      }

      await frames();
      expect(find.byKey(const ValueKey('in-cs2')), findsNothing);
      await tester.enterText(
        find.byKey(const ValueKey('review-note')),
        'hold the angle',
      );
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('review-done')));
      await frames();
      expect(find.byKey(const ValueKey('review-done')), findsNothing);

      await tester.pageBack();
      await frames();
      await tester.tap(find.text('Today'));
      await tester.pumpAndSettle();
      await tester.tap(
        find
            .byWidgetPredicate(
              (w) => w is IconButton && w.tooltip == 'Start the timer',
            )
            .first,
      );
      await settle(tester);
      expect(store.state!.active, isNotNull);

      // finished with the visitor's own score
      await tester.tap(find.text('Finish'));
      await settle(tester);
      await tester.enterText(find.byKey(const ValueKey('number')), '70');
      await tester.tap(find.text('Save'));
      await settle(tester);
      expect(store.state!.active, isNull);

      await tester.pumpWidget(const SizedBox());
      store.dispose();
    },
  );
}
