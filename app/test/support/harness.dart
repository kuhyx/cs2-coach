import 'package:cs2_coach/services/store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_coach.dart';

/// [child] in a MaterialApp with a Scaffold (for snack bars).
Widget host(Widget child) => MaterialApp(home: Scaffold(body: child));

/// A store over [coach] with its state loaded; disposed (and its poll timer
/// with it) after the widget tree is gone.
Future<CoachStore> loaded(WidgetTester tester, FakeCoach coach) async {
  final store = CoachStore(coach.api);
  await store.refresh();
  addTearDown(store.dispose);
  return store;
}

/// Shows [screen] built from a loaded store over [coach] (rebuilt on change).
Future<CoachStore> pumpScreen(
  WidgetTester tester,
  FakeCoach coach,
  Widget Function(CoachStore store) screen,
) async {
  final store = await loaded(tester, coach);
  await tester.pumpWidget(
    host(
      ListenableBuilder(listenable: store, builder: (_, _) => screen(store)),
    ),
  );
  await tester.pump();
  return store;
}

/// Lets a tap's posts and reloads finish, and the snack bar go.
Future<void> settle(WidgetTester tester) async {
  await tester.pumpAndSettle();
  await tester.pump(const Duration(seconds: 10));
  await tester.pumpAndSettle();
}

/// [coach]'s last POST as [action, body] (records compare maps by identity).
List<Object> lastPost(FakeCoach coach) => [
  coach.posts.last.$1,
  coach.posts.last.$2,
];
