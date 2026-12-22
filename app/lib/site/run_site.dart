/// The browser version's start: the same app over a coach in the page.
library;

import 'dart:async';

import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/site/data_dialog.dart';
import 'package:cs2_coach/site/site_coach.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Starts the app on this browser's data.
Future<void> runSite() async {
  final prefs = await SharedPreferences.getInstance();
  siteData = SiteCoach(
    read: () => prefs.getString(siteKey),
    write: (text) => unawaited(prefs.setString(siteKey, text)),
  );
  final store = CoachStore(
    CoachApi(
      // never reached: every call is answered in the page
      const CoachConfig(baseUrl: 'https://page.invalid', token: 'page'),
      client: siteData.client,
    ),
  );
  unawaited(store.refresh());
  runApp(
    CoachApp(
      store: store,
      // no videos here: the recordings are on the PC
      player: () => throw UnsupportedError('video'),
    ),
  );
}
