/// Matches: every played match, newest first, each with its report and its
/// top-down replay.
library;

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/metrics.dart';
import 'package:cs2_coach/data/round_review.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/map/match_map.dart';
import 'package:cs2_coach/screens/review_feedback.dart';
import 'package:cs2_coach/screens/review_round.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/site/data_dialog.dart';
import 'package:cs2_coach/site_app.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The match list.
class MatchesScreen extends StatelessWidget {
  /// The matches of [store]'s state.
  const new(this.store, {super.key});

  /// The coach.
  final CoachStore store;

  @override
  Widget build(BuildContext context) {
    final matches = store.state!.matches.reversed.toList();
    final fetch = Padding(
      padding: const EdgeInsets.all(AppSpacing.sm),
      child: OutlinedButton.icon(
        onPressed: () => siteApp
            ? importMatch(context, store)
            : runAction(
                context,
                () => store.act('ingest', {}),
                done: 'Fetching…',
              ),
        icon: const Icon(Icons.download),
        label: const Text(siteApp ? 'Import' : 'Fetch'),
      ),
    );
    if (matches.isEmpty) {
      return Column(
        children: [
          fetch,
          const Expanded(
            child: EmptyState(
              icon: Icons.sports_esports,
              title: 'Empty',
              message: siteApp ? 'coach.analyze' : 'Premier ▶',
            ),
          ),
        ],
      );
    }
    Widget row(BuildContext context, int i) {
      final m = matches[i];
      return ListTile(
        leading: CircleAvatar(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.xs),
            child: FittedBox(
              fit: BoxFit.scaleDown,
              child: Text(mapCode(m.map)),
            ),
          ),
        ),
        title: Text(
          '${mapName(m.map)} · ${fmt(m.metric('kills'), 0)}-'
          '${fmt(m.metric('deaths'), 0)}-${fmt(m.metric('assists'), 0)}'
          ' · ADR ${fmt(m.metric('adr'), 0)}',
        ),
        subtitle: Text(
          '${m.date} · ${m.summary}',
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
        ),
        trailing: const Icon(Icons.chevron_right),
        onTap: () => Navigator.push(
          context,
          MaterialPageRoute<void>(
            builder: (_) => MatchScreen(store: store, match: m),
          ),
        ),
      );
    }

    return Column(
      children: [
        fetch,
        Expanded(
          child: FitList(count: matches.length, extent: 76, item: row),
        ),
      ],
    );
  }
}

/// One match: its report and its map.
class MatchScreen extends StatefulWidget {
  /// The screen of [match].
  const new({
    required this.store,
    required this.match,
    this.tab = 0,
    super.key,
  });

  /// The coach.
  final CoachStore store;

  /// The match.
  final MatchSummary match;

  /// The tab it opens on (2: Rounds, for a review).
  final int tab;

  @override
  State<MatchScreen> createState() => _MatchScreenState();
}

class _MatchScreenState extends State<MatchScreen>
    with SingleTickerProviderStateMixin {
  late final _tabs = TabController(
    length: 4,
    vsync: this,
    initialIndex: widget.tab,
  );
  int _round = 1;
  String? _note;

  void _show(int round, String note) {
    setState(() {
      _round = round;
      _note = note;
    });
    _tabs.animateTo(3);
  }

  @override
  void dispose() {
    _tabs.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final m = widget.match;
    return AppPage(
      name: '${mapName(m.map)} · ${m.date}',
      tabs: TabBar(
        controller: _tabs,
        labelPadding: const EdgeInsets.symmetric(horizontal: AppSpacing.xs),
        tabs: const [
          Tab(text: 'Verdict'),
          Tab(text: 'Numbers'),
          Tab(text: 'Rounds'),
          Tab(text: 'Map'),
        ],
      ),
      // Off the system's gesture strip: the kill feed sat under it, and a
      // sideways swipe there switched apps (kuhy, 2026-12-17: "I can't
      // scroll this bottom chips").
      body: SafeArea(
        top: false,
        minimum: backRoom(),
        child: FitScreen(
          TabBarView(
            controller: _tabs,
            physics: const NeverScrollableScrollPhysics(),
            children: [
              _verdict(context, m),
              _numbers(m),
              _rounds(m),
              MatchMap(
                store: widget.store,
                id: m.id,
                map: m.map,
                round: _round,
                note: _note,
              ),
            ],
          ),
        ),
      ),
    );
  }

  static Widget _pad(Widget child) => Padding(
    padding: const EdgeInsets.symmetric(vertical: AppSpacing.xs),
    child: child,
  );

  Widget _verdict(BuildContext context, MatchSummary m) {
    final items = [
      for (final g in m.good) (true, g, ''),
      for (final (text, drill) in m.bad) (false, text, drill),
    ];
    return _pad(
      Section(
        'Verdict',
        fill: true,
        trailing: Text('${mapName(m.map)} · ${m.date}'),
        children: [
          ListTile(
            contentPadding: EdgeInsets.zero,
            onTap: () => showSheet(context, 'Verdict', [Text(m.summary)]),
            title: Text(
              m.summary,
              maxLines: 4,
              overflow: TextOverflow.ellipsis,
            ),
          ),
          Expanded(
            child: FitList(
              count: items.length,
              extent: 76,
              item: (context, i) {
                final (good, text, drill) = items[i];
                return ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(
                    good ? Icons.thumb_up : Icons.warning,
                    color: good
                        ? context.statusColors.success
                        : context.statusColors.danger,
                  ),
                  title: Text(
                    text,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                  subtitle: drill.isEmpty ? null : Text('Drill: $drill'),
                  onTap: () => showSheet(context, good ? 'Good' : 'Fix', [
                    Text(text),
                    if (drill.isNotEmpty) Text('Drill: $drill'),
                  ]),
                );
              },
            ),
          ),
        ],
      ),
    );
  }

  Widget _numbers(MatchSummary m) {
    final targets = [
      for (final MapEntry(:key, value: t)
          in widget.store.state!.matchTargets.entries)
        if (m.metric(key) case final v?) (t, v),
    ];
    Widget stat(String label, String key, [int digits = 1]) =>
        AppPill('$label ${fmt(m.metric(key), digits)}');
    return _pad(
      Section(
        'Numbers',
        fill: true,
        children: [
          Wrap(
            spacing: AppSpacing.xs,
            runSpacing: AppSpacing.xs,
            children: [
              stat('Rounds', 'rounds', 0),
              stat('K/D', 'kd', 2),
              stat('ADR', 'adr'),
              stat('HS %', 'hs_pct'),
            ],
          ),
          Expanded(
            child: FitList(
              count: targets.length,
              extent: 48,
              item: (_, i) {
                final (t, v) = targets[i];
                final ok = t.gap(v) <= 0;
                return ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(
                    ok ? Icons.check_circle : Icons.cancel,
                    color: ok
                        ? context.statusColors.success
                        : context.statusColors.danger,
                  ),
                  title: Text(
                    t.label,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  trailing: Text(
                    '${fmt(v)} (${t.higher ? '≥' : '≤'} ${fmt(t.target)})',
                  ),
                );
              },
            ),
          ),
        ],
      ),
    );
  }

  /// The Rounds tab, fresh with each state poll (Claude's reads land so).
  Widget _rounds(MatchSummary m) => ListenableBuilder(
    listenable: widget.store,
    builder: (_, _) => _roundsNow(m),
  );

  Widget _roundsNow(MatchSummary m) {
    // his review of each flagged round (null: not yet), the open ones first
    final seen = [
      for (var i = 0; i < m.flagged.length; i++)
        reviewOf(
          widget.store.roundReviews,
          m.id,
          _tickOf(m, i),
          m.flagged[i].$1,
        ),
    ];
    final order = [
      for (final reviewed in [false, true])
        for (var i = 0; i < seen.length; i++)
          if ((seen[i] != null) == reviewed) i,
    ];
    return _pad(
      Section(
        'Review',
        fill: true,
        children: [
          if (m.flagged.isEmpty)
            const Empty(Icons.check_circle, 'Clean')
          else
            const Wrap(
              spacing: AppSpacing.md,
              children: [
                Empty(Icons.play_circle_outline, 'Replay'),
                Empty(Icons.edit_note, 'Answer'),
                Empty(Icons.timer_outlined, 'Counted'),
              ],
            ),
          Expanded(
            child: FitList(
              count: m.flagged.length,
              extent: 72,
              item: (_, k) {
                final i = order[k];
                final (round, place, why, cmd) = m.flagged[i];
                final tick = _tickOf(m, i);
                final r = seen[i];
                return ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: CircleAvatar(
                    child: r != null ? const Icon(Icons.check) : Text('$round'),
                  ),
                  title: Text(
                    why,
                    maxLines: r == null ? 2 : 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  subtitle: _subtitle(place, r),
                  trailing: MergeSemantics(
                    child: AppTip(
                      word: 'Map',
                      demo: AppDemo.show,
                      child: IconButton(
                        key: ValueKey('map-$i'),
                        icon: const Icon(Icons.map),
                        onPressed: () => _show(
                          round,
                          place.isEmpty ? why : '$why, at $place',
                        ),
                      ),
                    ),
                  ),
                  onTap: () => Navigator.push(
                    context,
                    MaterialPageRoute<void>(
                      builder: (_) => ReviewRoundScreen(
                        store: widget.store,
                        match: m,
                        round: round,
                        place: place,
                        why: why,
                        cmd: cmd,
                        tick: tick,
                        guide: m.guides[i],
                        moment: _deathOf(m, i),
                        clip: m.clips.elementAtOrNull(i),
                        clipStatus: m.clipStatuses.elementAtOrNull(i),
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
          if (m.deathPlaces.isNotEmpty)
            Text(
              'Deaths: '
              '${[for (final (p, n) in m.deathPlaces) '$p × $n'].join(' · ')}',
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
        ],
      ),
    );
  }

  /// A round's list line: where he died, or his review and Claude's read.
  static Widget _subtitle(String place, RoundReview? r) {
    if (r == null) {
      return Text(place, maxLines: 1, overflow: TextOverflow.ellipsis);
    }
    final mine = Text(
      'Reviewed ${r.date}: ${r.note.replaceAll('\n', ' ')}',
      maxLines: r.feedback == null ? 2 : 1,
      overflow: TextOverflow.ellipsis,
    );
    final f = r.feedback;
    if (f == null) return mine;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        mine,
        Text(
          feedbackLine(f),
          key: const ValueKey('feedback-line'),
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
        ),
      ],
    );
  }

  static int _tickOf(MatchSummary m, int i) =>
      int0(obj(objs(m.raw['flagged_rounds'])[i])['tick']);

  /// The tick of the death flag [i] is about, null when the coach does not
  /// say (an older one: 5 s after its tick).
  static int? _deathOf(MatchSummary m, int i) {
    final d = obj(objs(m.raw['flagged_rounds'])[i])['death_tick'];
    return d is num ? d.toInt() : null;
  }
}
