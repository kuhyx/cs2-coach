import 'package:cs2_coach/services/app_player.dart';
import 'package:cs2_coach/services/player_scope.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_player.dart';

void main() {
  testWidgets('the scope hands its player factory to the screens below', (
    tester,
  ) async {
    AppPlayerFactory? seen;
    AppPlayer make() => FakePlayer();
    Widget probe() => Builder(
      builder: (context) {
        seen = PlayerScope.maybeOf(context);
        return const SizedBox();
      },
    );
    await tester.pumpWidget(probe());
    expect(seen, isNull);
    await tester.pumpWidget(PlayerScope(player: make, child: probe()));
    expect(seen, same(make));
    AppPlayer other() => FakePlayer();
    await tester.pumpWidget(PlayerScope(player: other, child: probe()));
    expect(seen, same(other));
    final a = PlayerScope(player: make, child: const SizedBox());
    expect(a.updateShouldNotify(PlayerScope(player: make, child: a)), isFalse);
  });
}
