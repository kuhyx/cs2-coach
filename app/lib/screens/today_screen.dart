/// Today: the running drill, today's drills, this week and the rating.
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/data/live.dart';
import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/map/replay_view.dart';
import 'package:cs2_coach/screens/ahead_sheet.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The first tab.
class TodayScreen extends StatelessWidget {
  /// Today from [store]'s state.
  const new(this.store, {super.key});

  /// The coach.
  final CoachStore store;

  @override
  Widget build(BuildContext context) {
    final st = store.state!;
    final live = st.active;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.xs),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (live != null) LiveCard(store, live),
          Expanded(child: _drills(context, st)),
          _week(st),
          _rating(context, st),
        ],
      ),
    );
  }

  Widget _drills(BuildContext context, CoachState st) {
    final items = todayPlan(
      st.plan,
      st.sessions,
      st.today,
      owed: st.owed,
      played: st.played,
    );
    final total = items.fold(0, (n, i) => n + i.minutes);
    final done = items.where((i) => i.done).length;
    Widget row(BuildContext context, int i, int lines) {
      final it = items[i];
      final d = it.drill;
      final resume = st.resume.contains(d.id);
      return ListTile(
        contentPadding: EdgeInsets.zero,
        leading: Icon(
          it.done ? Icons.check_circle : Icons.radio_button_unchecked,
          color: it.done ? AppPalette.success : null,
        ),
        title: Text(d.name, maxLines: 1, overflow: TextOverflow.ellipsis),
        subtitle: Text(
          [
            if (it.owed > 0) 'Lock: ${it.owed}′ more today',
            if (it.played > 0) '${it.played}′ already played',
            if (st.plan.drill(d.leadIn) case final lead?)
              'Starts with ${lead.name} ${lead.minutes}′',
            if (it.focus) 'Focus: ${d.gate}',
            if (it.maintenance) 'Passed: keep it sharp',
            d.how,
          ].join(' · '),
          maxLines: lines,
          overflow: TextOverflow.ellipsis,
        ),
        onTap: () => showSheet(context, d.name, [
          Text('Gate: ${d.gate}'),
          const SizedBox(height: AppSpacing.sm),
          Text(d.how),
          if (d.where.isNotEmpty) ...[
            const SizedBox(height: AppSpacing.sm),
            Text(d.where, style: Theme.of(context).textTheme.bodySmall),
          ],
        ]),
        trailing: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(it.drilled ? '${it.played}/${it.full}′' : '${it.minutes}′'),
            // all its minutes played: not offered again (kuhy, 2026-12-18:
            // "why give me the play button if I am already finished")
            if (!it.drilled)
              IconButton(
                key: ValueKey('start-${d.id}'),
                tooltip: !resume
                    ? 'Start in CS2 on the PC'
                    : 'Resume in CS2 on the PC: ${it.minutes}′ left',
                icon: Icon(!resume ? Icons.play_circle : Icons.replay),
                onPressed: st.active != null
                    ? null
                    : () => runAction(
                        context,
                        () => store.act('start', {'drill': d.id}),
                        done: !resume
                            ? 'Starting ${d.name} on the PC'
                            : 'Resuming ${d.name} on the PC: '
                                  '${it.minutes}′ left',
                      ),
              ),
          ],
        ),
      );
    }

    return Section(
      "Today's drill",
      fill: true,
      trailing: Row(
        mainAxisSize: MainAxisSize.min,
        children: [Text('$done/${items.length} · $total′'), AheadButton(store)],
      ),
      children: [
        Expanded(
          // the rows share the height: a long "how" wraps onto the room
          // left instead of one cut line (kuhy, 2026-12-18: "all this free
          // real estate on desktop that is being wasted and text truncated")
          child: LayoutBuilder(
            builder: (context, box) {
              final lines = rowLines(box.maxHeight, items.length);
              return FitList(
                count: items.length,
                extent: _rowBase + _lineH * lines,
                item: (context, i) => Align(
                  alignment: Alignment.topCenter,
                  child: row(context, i, lines),
                ),
              );
            },
          ),
        ),
      ],
    );
  }

  Widget _week(CoachState st) {
    final c = cycleInfo(st.plan, st.today);
    final week = c.week;
    // the minutes played for the week's days, every drill: the count today's
    // plan and the lock use (kuhy, 2026-12-18: "THE SAME EXACT LOGIC
    // EVERYWHERE")
    final done = st.played.entries
        .where((e) => e.key.compareTo(c.weekStart) >= 0)
        .where((e) => e.key.compareTo(c.weekEnd) <= 0)
        .fold(0, (n, e) => n + e.value.values.fold(0, (a, b) => a + b));
    final target = (week?.drillsH ?? 0) * 60;
    // every match the coach fetched counts, Premier or not (kuhy, 2026-12-18:
    // "regular ranked ones, the ones on mirage and de dust 2")
    final games = st.matches
        .where((m) => m.date.compareTo(c.weekStart) >= 0)
        .where((m) => m.date.compareTo(c.weekEnd) <= 0)
        .fold(0, (n, m) => n + m.minutes);
    return Section(
      c.started ? (week?.name ?? 'This week') : 'Starts in ${c.daysToStart} d',
      trailing: Text('Cycle ${c.cycle} · week ${c.cycleWeek + 1}'),
      children: [
        if (c.phase case final p?)
          Text(
            'Month ${c.month}: ${p.name} (${p.target}). ${p.goal}',
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
        Text(
          'Drills ${fmt(done / 60)} / ${fmt(target / 60)} h'
          '${week == null ? '' : ' · games ${fmt(games / 60)} / '
                    '${fmt(week.gamesH)} h · '
                    'review ${fmt(week.reviewH)} h'}',
        ),
        const SizedBox(height: AppSpacing.xs),
        LinearProgressIndicator(
          value: target == 0 ? 0 : math.min(1, done / target),
        ),
      ],
    );
  }

  Widget _rating(BuildContext context, CoachState st) {
    final last = st.ratings.isEmpty ? null : st.ratings.last.rating;
    final expect = expectedRating(st.plan, st.today);
    final goal = st.plan.milestones.isEmpty ? 0.0 : st.plan.milestones.last.$2;
    return Section(
      'Premier rating',
      trailing: IconButton(
        tooltip: 'Log rating',
        icon: const Icon(Icons.add_chart),
        onPressed: () async {
          final v = await askNumber(
            context,
            title: 'Premier rating',
            label: 'Rating',
            initial: last,
          );
          if (v == null || !context.mounted) return;
          await runAction(
            context,
            () => store.act('rating', {'rating': v, 'date': st.today}),
            done: 'Saved',
          );
        },
      ),
      children: [
        Text(
          '${last == null ? '–' : fmt(last, 0)} · '
          'plan today ${fmt(expect, 0)} · goal ${fmt(goal, 0)}'
          '${last == null ? '' : ' · ${last >= expect ? '+' : ''}'
                    '${fmt(last - expect, 0)}'}',
        ),
      ],
    );
  }
}

/// The running drill: what the game confirmed, finish and abort.
class LiveCard extends StatelessWidget {
  /// The card of [live].
  const new(this.store, this.live, {super.key});

  /// The coach.
  final CoachStore store;

  /// The session.
  final Live live;

  @override
  Widget build(BuildContext context) {
    final drill = store.state!.plan.drill(live.drill);
    final ev = live.evidence;
    Widget check(String what, {required bool ok}) => Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(
          ok ? Icons.check : Icons.close,
          size: 16,
          color: ok ? AppPalette.success : AppPalette.danger,
        ),
        Text(what),
      ],
    );
    return Section(
      '${drill?.name ?? live.drill} · ${live.target}',
      trailing: Text(clock(ev.elapsed.toDouble())),
      children: [
        Wrap(
          spacing: AppSpacing.sm,
          children: [
            check('CS2', ok: ev.cs2),
            check('Game link', ok: ev.gsi),
            check('On the map', ok: ev.onMap),
            check(ev.verified ? 'Verified' : 'Not verified', ok: ev.verified),
          ],
        ),
        Text(
          'Played ${fmt(ev.activeMin)} / ${fmt(ev.needMin)} min'
          '${live.block.isEmpty ? '' : ' · block ${live.block}'}',
        ),
        LinearProgressIndicator(
          value: ev.needMin == 0 ? 1 : math.min(1, ev.activeMin / ev.needMin),
          color: ev.okTime ? AppPalette.success : null,
        ),
        Text(
          '${ev.shotsLabel} ${ev.shots}/${ev.needShots} · kills ${ev.kills}'
          '${ev.score == null ? '' : ' · score ${fmt(ev.score)}'}',
        ),
        if (live.stage == 'score')
          const Text('Verified: type your result to log it.'),
        const SizedBox(height: AppSpacing.sm),
        Row(
          children: [
            FilledButton.icon(
              onPressed: () => _finish(context, drill),
              icon: const Icon(Icons.stop_circle),
              label: const Text('Finish'),
            ),
            const SizedBox(width: AppSpacing.sm),
            OutlinedButton(
              onPressed: () => runAction(
                context,
                () => store.act('abort', {}),
                done: 'Aborted',
              ),
              child: const Text('Abort'),
            ),
          ],
        ),
      ],
    );
  }

  Future<void> _finish(BuildContext context, Drill? drill) async {
    final ev = live.evidence;
    final typed =
        (ev.askScore || drill?.score == 'self' || live.stage == 'score') &&
        ev.verified;
    // A short DM block ends only once he confirms it (review 1797531901):
    // Finish next to the map's end is no slip that costs his Sunday.
    if (!typed && !ev.verified && live.drill == 'dm') {
      final yes = await confirmDestructive(
        context,
        title: 'End block?',
        message:
            '${fmt(ev.activeMin, 0)}/${fmt(ev.needMin, 0)} min, '
            '${ev.dmMaps} maps',
        confirmLabel: 'End block',
      );
      if (!yes || !context.mounted) return;
    }
    if (!typed) {
      try {
        await store.act('finish', {});
        if (context.mounted) {
          showToast(
            context,
            ev.verified
                ? 'Logged'
                : 'Ended short: ${fmt(ev.activeMin)} min credited to the lock, '
                      'the drill stays open',
          );
        }
        return;
      } on CoachApiException catch (e) {
        if (!context.mounted) return;
        if (e.message != 'score') {
          showError(context, describe(e));
          return;
        }
      }
    }
    if (!context.mounted) return;
    final v = await askNumber(
      context,
      title: drill?.name ?? live.drill,
      label: 'Your result',
      hint: drill?.gate,
    );
    if (v == null || !context.mounted) return;
    await runAction(
      context,
      () => store.act('finish', {'value': v}),
      done: 'Logged',
    );
  }
}

/// A drill row's height with one subtitle line: the title and the padding.
const double _rowBase = 40;

/// One more subtitle line (bodyMedium, 20 px).
const double _lineH = 20;

/// The subtitle lines each of [count] rows gets in [height]: 1 to 6, so a
/// drill's "how" reads whole on a tall screen and stays one line on a short
/// one (the rest is in its sheet).
int rowLines(double height, int count) => count == 0 || !height.isFinite
    ? 1
    : ((height / count - _rowBase) / _lineH).floor().clamp(1, 6);
