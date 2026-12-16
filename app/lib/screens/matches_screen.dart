/// Matches: every played match, newest first, each with its report and its
/// top-down replay.
library;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/map/match_map.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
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
        onPressed: () => runAction(
          context,
          () => store.act('ingest', {}),
          done: 'Looking for new matches on the PC',
        ),
        icon: const Icon(Icons.download),
        label: const Text('Fetch new matches'),
      ),
    );
    if (matches.isEmpty) {
      return Column(
        children: [
          fetch,
          const Expanded(
            child: EmptyState(
              icon: Icons.sports_esports,
              title: 'No matches yet',
              message: 'Play a Premier match; the coach picks up its demo.',
            ),
          ),
        ],
      );
    }
    return ListView(
      children: [
        fetch,
        for (final m in matches)
          ListTile(
            leading: CircleAvatar(child: Text(mapCode(m.map))),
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
          ),
      ],
    );
  }
}

/// One match: its report and its map.
class MatchScreen extends StatefulWidget {
  /// The screen of [match].
  const new({required this.store, required this.match, super.key});

  /// The coach.
  final CoachStore store;

  /// The match.
  final MatchSummary match;

  @override
  State<MatchScreen> createState() => _MatchScreenState();
}

class _MatchScreenState extends State<MatchScreen>
    with SingleTickerProviderStateMixin {
  late final _tabs = TabController(length: 2, vsync: this);
  int _round = 1;

  void _show(int round) {
    setState(() => _round = round);
    _tabs.animateTo(1);
  }

  @override
  void dispose() {
    _tabs.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final m = widget.match;
    return Scaffold(
      appBar: AppBar(
        title: Text('${mapName(m.map)} · ${m.date}'),
        bottom: TabBar(
          controller: _tabs,
          tabs: const [
            Tab(text: 'Report'),
            Tab(text: 'Map'),
          ],
        ),
      ),
      body: TabBarView(
        controller: _tabs,
        physics: const NeverScrollableScrollPhysics(),
        children: [
          _report(context, m),
          MatchMap(store: widget.store, id: m.id, map: m.map, round: _round),
        ],
      ),
    );
  }

  Widget _report(BuildContext context, MatchSummary m) {
    final targets = widget.store.state!.matchTargets;
    Widget stat(String label, String key, [int digits = 1]) =>
        Chip(label: Text('$label ${fmt(m.metric(key), digits)}'));
    return ListView(
      padding: const EdgeInsets.all(AppSpacing.sm),
      children: [
        Section(
          'Verdict',
          children: [
            Text(m.summary),
            for (final g in m.good)
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.thumb_up, color: AppPalette.success),
                title: Text(g),
              ),
            for (final (text, drill) in m.bad)
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.warning, color: AppPalette.danger),
                title: Text(text),
                subtitle: drill.isEmpty ? null : Text('Drill: $drill'),
              ),
          ],
        ),
        Section(
          'Numbers',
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
            for (final MapEntry(:key, value: t) in targets.entries)
              if (m.metric(key) case final v?)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  dense: true,
                  leading: Icon(
                    t.gap(v) <= 0 ? Icons.check_circle : Icons.cancel,
                    color: t.gap(v) <= 0
                        ? AppPalette.success
                        : AppPalette.danger,
                  ),
                  title: Text(t.label),
                  trailing: Text(
                    '${fmt(v)} (${t.higher ? '≥' : '≤'} ${fmt(t.target)})',
                  ),
                ),
          ],
        ),
        if (m.flagged.isNotEmpty)
          Section(
            'Rounds to look at',
            children: [
              for (final (round, place, why) in m.flagged)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: CircleAvatar(child: Text('$round')),
                  title: Text(why),
                  subtitle: Text(place),
                  trailing: const Icon(Icons.map),
                  onTap: () => _show(round),
                ),
            ],
          ),
        if (m.deathPlaces.isNotEmpty)
          Section(
            'Where you died',
            children: [
              for (final (place, n) in m.deathPlaces) Text('$place × $n'),
            ],
          ),
      ],
    );
  }
}
