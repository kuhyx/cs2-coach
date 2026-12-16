/// CS2 Coach: kuhy's training coach on his phone and desktop.
library;

import 'dart:async';

import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/services/app_player.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:material_ui/material_ui.dart';
import 'package:media_kit/media_kit.dart';

/// The coach's state for the app's lifetime (set by [main]).
late final CoachStore store;

/// Starts the app against the build's coach.
void main() {
  WidgetsFlutterBinding.ensureInitialized();
  MediaKit.ensureInitialized();
  store = CoachStore(CoachApi(CoachConfig.fromEnvironment()));
  unawaited(store.refresh());
  runApp(CoachApp(store: store, player: MediaKitPlayer.new));
}
