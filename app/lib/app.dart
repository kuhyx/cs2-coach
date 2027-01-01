/// The app: a dark theme and six tabs (Today, Plan, Progress, Matches,
/// Reviews, Callouts), a bottom bar on the phone and a rail on the desktop.
library;

import 'package:cs2_coach/screens/callouts_screen.dart';
import 'package:cs2_coach/screens/connect_dialog.dart';
import 'package:cs2_coach/screens/health_dialog.dart';
import 'package:cs2_coach/screens/matches_screen.dart';
import 'package:cs2_coach/screens/offline_dialog.dart';
import 'package:cs2_coach/screens/plan_screen.dart';
import 'package:cs2_coach/screens/progress_screen.dart';
import 'package:cs2_coach/screens/reviews_screen.dart';
import 'package:cs2_coach/screens/steam_dialog.dart';
import 'package:cs2_coach/screens/today_screen.dart';
import 'package:cs2_coach/services/app_player.dart';
import 'package:cs2_coach/services/player_scope.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/site/data_dialog.dart';
import 'package:cs2_coach/site_app.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:cs2_coach/ui/zoom.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The root widget.
class CoachApp extends StatelessWidget {
  /// The app over [store]; [player] makes the review videos' players.
  const new({required this.store, required this.player, super.key});

  /// The coach.
  final CoachStore store;

  /// Makes a video player.
  final AppPlayerFactory player;

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'CS2 Coach',
    debugShowCheckedModeBanner: false,
    theme: buildLightTheme(),
    darkTheme: buildDarkTheme(),
    // The player scope sits above the routes, so a review opened from any
    // screen can play a clip.
    builder: (context, child) => PlayerScope(
      player: player,
      // on the desktop the whole UI is scaled to the window (ui/zoom.dart)
      child: AppZoom(child: child ?? const SizedBox()),
    ),
    home: HomeShell(store: store, player: player),
  );
}

/// The tabs around the coach's state.
class HomeShell extends StatefulWidget {
  /// The shell over [store].
  const new({required this.store, required this.player, super.key});

  /// The coach.
  final CoachStore store;

  /// Makes a video player.
  final AppPlayerFactory player;

  @override
  State<HomeShell> createState() => _HomeShellState();
}

typedef _Tab = (String, IconData, Widget Function());

class _HomeShellState extends State<HomeShell> {
  int _tab = 0;
  final GlobalKey _page = GlobalKey();

  CoachStore get _store => widget.store;

  late final List<_Tab> _tabs = [
    ('Today', Icons.today, () => TodayScreen(_store)),
    ('Plan', Icons.calendar_month, () => PlanScreen(_store)),
    ('Progress', Icons.show_chart, () => ProgressScreen(_store)),
    ('Matches', Icons.map, () => MatchesScreen(_store)),
    // reviews are of screen recordings, which need the PC
    if (!siteApp)
      (
        'Reviews',
        Icons.rate_review,
        () => ReviewsScreen(_store, widget.player),
      ),
    ('Callouts', Icons.place, () => CalloutsScreen(_store)),
  ];

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: _store,
    builder: (context, _) {
      final st = _store.state;
      final open = st?.reviews.fold(0, (n, r) => n + r.open) ?? 0;
      Widget icon(int i) {
        final i0 = Icon(_tabs[i].$2);
        return i == 4 && open > 0 ? Badge(label: Text('$open'), child: i0) : i0;
      }

      final body = FitScreen(st == null ? _loading() : _tabs[_tab].$3());
      final wide = MediaQuery.sizeOf(context).width >= 800;
      final places = [
        for (final (i, t) in _tabs.indexed)
          NavigationDestination(icon: icon(i), label: t.$1),
      ];
      // the whole app's buttons: beside the places in a wide window; on the
      // phone under Today's page (and while nothing is loaded yet)
      final actions = [
        if (_store.steamToken case 'missing' || 'expired')
          TextButton.icon(
            key: const ValueKey('steam-connect'),
            onPressed: () => connectSteam(context, _store),
            icon: Icon(
              _store.steamToken == 'expired' ? Icons.link_off : Icons.link,
              color: _store.steamToken == 'expired'
                  ? context.statusColors.danger
                  : null,
            ),
            label: const Text('Steam'),
          ),
        ?healthButton(context, _store),
        if (_store.sync case final sync?)
          MergeSemantics(
            child: AppTip(
              word: 'Offline',
              demo: AppDemo.download,
              child: IconButton(
                icon: const Icon(Icons.download_for_offline),
                onPressed: () => showOfflineCopy(context, _store, sync),
              ),
            ),
          ),
        if (siteApp)
          MergeSemantics(
            child: AppTip(
              word: 'Data',
              demo: AppDemo.open,
              child: IconButton(
                key: const ValueKey('site-data'),
                icon: const Icon(Icons.folder_open),
                onPressed: () => showSiteData(context, _store),
              ),
            ),
          )
        else
          MergeSemantics(
            child: AppTip(
              word: 'Coach',
              demo: AppDemo.sync,
              child: IconButton(
                icon: const Icon(Icons.settings_ethernet),
                onPressed: () => connectCoach(context, _store),
              ),
            ),
          ),
        IconButton(
          tooltip: 'Refresh',
          icon: const Icon(Icons.refresh),
          onPressed: _store.refresh,
        ),
      ];
      return AppPage(
        name: _tabs[_tab].$1,
        actions: wide ? actions : const [],
        tabs: wide
            ? AppPlaces(
                destinations: places,
                selectedIndex: _tab,
                onDestinationSelected: _select,
              )
            : null,
        body: Column(
          // kept when the places move: the page is not built anew on turning
          key: _page,
          children: [
            if (_store.error != null && st != null)
              AppCard(
                padding: EdgeInsets.zero,
                child: ListTile(
                  leading: Icon(
                    Icons.cloud_off,
                    color: context.statusColors.warning,
                  ),
                  title: Text(offlineText(_store)),
                  trailing: TextButton(
                    onPressed: _store.refresh,
                    child: const Text('Retry'),
                  ),
                ),
              ),
            Expanded(child: body),
            // in the page, not over it: the screens never scroll
            if (!wide && (_tab == 0 || st == null))
              Wrap(alignment: WrapAlignment.center, children: actions),
          ],
        ),
        bottomNavigationBar: wide
            ? null
            : NavigationBar(
                selectedIndex: _tab,
                onDestinationSelected: _select,
                destinations: places,
              ),
      );
    },
  );

  void _select(int i) => setState(() => _tab = i);

  Widget _loading() => siteApp
      // the coach is in the page: only ever a moment
      ? const Center(child: AppProgress())
      : _store.needsToken
      ? Column(
          children: [
            const Expanded(
              child: EmptyState(icon: Icons.key, title: 'Connect', message: ''),
            ),
            Padding(
              padding: const EdgeInsets.all(AppSpacing.md),
              child: FilledButton(
                key: const ValueKey('connect-start'),
                onPressed: () => connectCoach(context, _store),
                child: const Text('Connect'),
              ),
            ),
          ],
        )
      : _store.error == null
      ? const Center(child: AppProgress())
      : Column(
          children: [
            const Expanded(
              child: EmptyState(
                icon: Icons.cloud_off,
                title: 'Offline',
                message: 'cs2.kuhy.duckdns.org',
              ),
            ),
            Text('${_store.api.config.baseUrl}: ${_store.error}'),
            Padding(
              padding: const EdgeInsets.all(AppSpacing.md),
              child: Wrap(
                spacing: AppSpacing.sm,
                children: [
                  OutlinedButton.icon(
                    key: const ValueKey('connect-retry'),
                    onPressed: () => connectCoach(context, _store),
                    icon: const Icon(Icons.edit),
                    label: const Text('Address'),
                  ),
                  FilledButton(
                    onPressed: _store.refresh,
                    child: const Text('Retry'),
                  ),
                ],
              ),
            ),
          ],
        );
}
