/// The app's video-player factory, for screens opened from anywhere (a
/// flagged round's review opens from the Matches tab and from the week card).
library;

import 'package:cs2_coach/services/app_player.dart';
import 'package:material_ui/material_ui.dart';

/// Hands [player] to the screens below it.
class PlayerScope extends InheritedWidget {
  /// Gives [child] and its routes [player].
  const new({required this.player, required super.child, super.key});

  /// Makes a video player.
  final AppPlayerFactory player;

  /// The factory above [context], null when there is none.
  static AppPlayerFactory? maybeOf(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<PlayerScope>()?.player;

  @override
  bool updateShouldNotify(PlayerScope oldWidget) => player != oldWidget.player;
}
