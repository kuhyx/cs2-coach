/// CS2 Coach: kuhy's training coach on his phone and desktop.
library;

import 'dart:async';
import 'dart:io';

import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/services/app_player.dart';
import 'package:cs2_coach/services/connection.dart';
import 'package:cs2_coach/services/self_update.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:material_ui/material_ui.dart';
import 'package:media_kit/media_kit.dart';

/// The coach's state for the app's lifetime (set by [main]).
late final CoachStore store;

/// Starts the app against the coach kuhy connected it to, else the build's.
Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  MediaKit.ensureInitialized();
  final config = await loadConfig(CoachConfig.fromEnvironment());
  store = CoachStore(CoachApi(config));
  unawaited(store.refresh());
  runApp(CoachApp(store: store, player: MediaKitPlayer.new));
  // a new build installed while this window is open: it reopens on it
  if (Platform.isLinux) SelfUpdate(SelfUpdateIo.system()).begin();
}
