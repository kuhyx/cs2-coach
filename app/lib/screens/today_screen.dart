/// Today: the running drill, today's drills, this week and the rating.
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/data/live.dart';
import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/metrics.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/map/replay_view.dart';
import 'package:cs2_coach/phone/phone_screen.dart';
import 'package:cs2_coach/screens/ahead_sheet.dart';
import 'package:cs2_coach/screens/catch_up.dart';
import 'package:cs2_coach/screens/changes_sheet.dart';
import 'package:cs2_coach/screens/rung_line.dart';
import 'package:cs2_coach/screens/week_card.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/site_app.dart';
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
          // spray: its rung is the one big line (idea 1797797687-0)
          if (live != null && live.rung.isNotEmpty)
            Expanded(child: RungLine(live))
          else ...[
            Expanded(child: _drills(context, st)),
            WeekCard(store),
            _rating(context, st),
          ],
        ],
      ),
    );
  }

  Widget _drills(BuildContext context, CoachState st) {
    final plan = st.planOf(st.today);
    // a drill played in full is not on the list at all, as on the lock
    // (kuhy, 2026-12-19: "why do I still see those cs2 peek drill in cs2
    // coach if I supposedly finished them already")
    final items = [
      for (final i in plan)
        if (!i.drilled) i,
    ];
    // nothing left to play, as the daily limits say: only what the week still
    // wants of the drills missed is shown (kuhy, 2026-12-29: "if ... I already
    // done them then don't show me an drill to be done")
    final closed = st.todayDone;
    // drilled while the lock still wants minutes: those are what is left
    final total = plan.fold(0, (n, i) => n + (i.drilled ? i.owed : i.minutes));
    final done = plan.where((i) => i.done).length;
    List<Widget> actions(Drill d, TodayItem it, {required bool resume}) => [
      ChangesButton(store, d.id, d.name),
      PhoneDrillButton(store, d.id),
      Text(
        it.played > 0
            ? '${it.played}/${it.played + it.minutes}′'
            : '${it.minutes}′',
      ),
      MergeSemantics(
        child: AppTip(
          word: siteApp || !resume ? 'Start' : 'Resume: ${it.minutes}′',
          demo: siteApp ? AppDemo.timer : AppDemo.play,
          child: IconButton(
            key: ValueKey('start-${d.id}'),
            icon: Icon(!resume ? Icons.play_circle : Icons.replay),
            onPressed: st.active != null
                ? null
                : () => runAction(
                    context,
                    () => store.act('start', {'drill': d.id}),
                    done: siteApp
                        ? 'Started: ${d.name}'
                        : !resume
                        ? 'Starting ${d.name}'
                        : 'Resuming ${d.name}: ${it.minutes}′',
                  ),
          ),
        ),
      ),
    ];

    Widget row(BuildContext context, int i, int lines) {
      final it = items[i];
      final d = it.drill;
      final resume = st.resume.contains(d.id);
      // beside the phone button a long name needs a second line, or a third
      final nameLines = lines > 5
          ? 3
          : lines > 3
          ? 2
          : 1;
      // with big text the buttons go under the drill, not beside its name
      final big = textScaleOf(context) > 1;
      final tile = ListTile(
        contentPadding: EdgeInsets.zero,
        leading: const Icon(Icons.radio_button_unchecked),
        title: Text(
          d.name,
          maxLines: nameLines,
          overflow: TextOverflow.ellipsis,
        ),
        // one sentence (kuhy, 2026-12-19: "make ALL DESCRIPTIONS OF
        // EVERYTHING ONE SENTENCE MAX"); the gate is in its sheet
        subtitle: Text(
          d.how,
          maxLines: lines > 3 ? lines - nameLines : lines,
          overflow: TextOverflow.ellipsis,
        ),
        onTap: () => showSheet(context, d.name, [
          Text('Gate: ${d.gate}'),
          const SizedBox(height: AppSpacing.sm),
          Text(d.how),
          if (d.where.isNotEmpty) ...[
            const SizedBox(height: AppSpacing.sm),
            // its own context: a theme change reaches an open sheet
            Builder(
              builder: (context) =>
                  Text(d.where, style: Theme.of(context).textTheme.bodySmall),
            ),
          ],
        ]),
        trailing: big
            ? null
            : Row(
                mainAxisSize: MainAxisSize.min,
                children: actions(d, it, resume: resume),
              ),
      );
      return big
          ? Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                tile,
                Wrap(
                  alignment: WrapAlignment.end,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: actions(d, it, resume: resume),
                ),
              ],
            )
          : tile;
    }

    return Section(
      'Today',
      fill: true,
      trailing: Wrap(
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          Text('$done/${plan.length}${closed ? '' : ' · $total′'}'),
          if (!closed) PhoneButton(store),
          AheadButton(store),
        ],
      ),
      children: [
        Expanded(
          // the rows share the height: a long "how" wraps onto the room
          // left instead of one cut line (kuhy, 2026-12-18: "all this free
          // real estate on desktop that is being wasted and text truncated")
          child: closed
              ? _closed(context, st)
              : items.isEmpty
              ? Text(plan.isEmpty ? 'None' : 'Owed $total′')
              : LayoutBuilder(
                  builder: (context, box) {
                    final lines = rowLines(box.maxHeight, items.length);
                    return FitList(
                      count: items.length,
                      extent:
                          _rowBase +
                          _lineH * lines +
                          (textScaleOf(context) > 1 ? 48 : 0),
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

  /// A day that asks nothing more, with the drills the week still wants.
  Widget _closed(BuildContext context, CoachState st) => SingleChildScrollView(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        DoneToday(bank: st.bankPaid),
        const SizedBox(height: AppSpacing.sm),
        Wrap(
          spacing: AppSpacing.sm,
          runSpacing: AppSpacing.xs,
          children: [...catchUpChips(context, store).values],
        ),
      ],
    ),
  );

  Widget _rating(BuildContext context, CoachState st) {
    final last = st.ratings.isEmpty ? null : st.ratings.last.rating;
    final expect = expectedRating(st.plan, st.today);
    final goal = st.plan.milestones.isEmpty ? 0.0 : st.plan.milestones.last.$2;
    return Section(
      'Premier',
      trailing: MergeSemantics(
        child: AppTip(
          word: 'Log',
          demo: AppDemo.add,
          child: IconButton(
            icon: const Icon(Icons.add_chart),
            onPressed: () async {
              final v = await askNumber(
                context,
                title: 'Premier',
                label: 'Rating',
                initial: last,
              );
              if (v == null || !context.mounted) return;
              // written this way round so that NaN is refused too
              if (!(v >= 0 && v <= maxRating)) {
                showError(context, 'Rating: 0-$maxRating');
                return;
              }
              await runAction(
                context,
                () => store.act('rating', {'rating': v, 'date': st.today}),
                done: 'Saved',
              );
            },
          ),
        ),
      ),
      children: [
        Wrap(
          spacing: AppSpacing.md,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Text(last == null ? '–' : fmt(last, 0)),
            _stat(Icons.event, 'Plan ${fmt(expect, 0)}'),
            _stat(Icons.flag, 'Goal ${fmt(goal, 0)}'),
            if (last != null)
              Text('${last >= expect ? '+' : ''}${fmt(last - expect, 0)}'),
          ],
        ),
      ],
    );
  }

  static Widget _stat(IconData icon, String text) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Icon(icon, size: 16),
      const SizedBox(width: AppSpacing.xs),
      Flexible(child: Text(text)),
    ],
  );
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
          color: ok
              ? context.statusColors.success
              : context.statusColors.danger,
        ),
        Text(what),
      ],
    );
    return Section(
      '${drill?.name ?? live.drill} · ${live.target}',
      trailing: Text(clock(ev.elapsed.toDouble())),
      children: [
        // until he is on the map: one sentence on what the start waits for
        if (live.wait.isNotEmpty && !siteApp)
          Text(live.wait, style: Theme.of(context).textTheme.titleMedium)
        else if (!siteApp)
          Wrap(
            spacing: AppSpacing.sm,
            children: [
              check('CS2', ok: ev.cs2),
              check('Link', ok: ev.gsi),
              check('Map', ok: ev.onMap),
              check(ev.verified ? 'Verified' : 'Unverified', ok: ev.verified),
            ],
          ),
        Row(
          spacing: AppSpacing.sm,
          children: [
            if (ev.okTime) const AppDot(tone: AppPillTone.success),
            Expanded(
              child: Text(
                '${fmt(ev.activeMin)} / ${fmt(ev.needMin)} min'
                '${live.block.isEmpty ? '' : ' · Block ${live.block}'}',
              ),
            ),
          ],
        ),
        // room, so the bar is not behind the text
        const SizedBox(height: AppSpacing.xs),
        LinearProgressIndicator(
          value: ev.needMin == 0 ? 1 : math.min(1, ev.activeMin / ev.needMin),
        ),
        if (!siteApp)
          Wrap(
            spacing: AppSpacing.md,
            children: [
              Text('${ev.shotsLabel} ${ev.shots}/${ev.needShots}'),
              Text('Kills ${ev.kills}'),
              if (ev.score != null) Text('Score ${fmt(ev.score)}'),
            ],
          ),
        if (live.stage == 'score') const Text('Score?'),
        const SizedBox(height: AppSpacing.sm),
        Wrap(
          spacing: AppSpacing.sm,
          runSpacing: AppSpacing.sm,
          children: [
            FilledButton.icon(
              onPressed: () => _finish(context, drill),
              icon: const Icon(Icons.stop_circle),
              label: const Text('Finish'),
            ),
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
        title: 'End?',
        message:
            '${fmt(ev.activeMin, 0)}/${fmt(ev.needMin, 0)} min, '
            '${ev.dmMaps} maps',
        confirmLabel: 'End',
      );
      if (!yes || !context.mounted) return;
    }
    if (!typed) {
      try {
        await store.act('finish', {});
        if (context.mounted) {
          showToast(
            context,
            ev.verified ? 'Logged' : 'Credited ${fmt(ev.activeMin)} min',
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
      label: 'Result',
      hint: drill?.gate,
      initial: ev.score,
    );
    if (v == null || !context.mounted) return;
    await runAction(
      context,
      () => store.act('finish', {'value': v}),
      done: ev.verified ? 'Logged' : 'Saved',
    );
  }
}

/// A drill row's height with one subtitle line: the title and the padding.
const double _rowBase = 40;

/// One more subtitle line (bodyMedium, 20 px).
const double _lineH = 20;

/// The lines each of [count] rows gets in [height]: 1 to 12 (three of a tall
/// row's are the title's further ones and their room, the rest the
/// subtitle's: 9 hold the longest "how" beside the phone button), so a
/// drill's "how" reads whole on a tall screen and stays one line on a short
/// one (the rest is in its sheet).
int rowLines(double height, int count) => count == 0 || !height.isFinite
    ? 1
    : ((height / count - _rowBase) / _lineH).floor().clamp(1, 12);
