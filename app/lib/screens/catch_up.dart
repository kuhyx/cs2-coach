/// The drills the week still wants of the days gone by and of today, once the
/// lock's bank paid them: they start today (coach/catchup.py; kuhy,
/// 2026-12-30: "wth is with those missed drills on tuesday and wednesday, WHY
/// WERE THEY NOT SHOWN AS TO BE DONE TODAY").
library;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/data/weekfill.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:material_ui/material_ui.dart';

/// Day -> (its drill, the minutes a start of it plays), up to [st]'s today:
/// what the week still wants of it, or today's own minutes while the lock asks
/// that drill of today (coach/catchup.py slot).
Map<String, (Drill, int)> catchUp(CoachState st) {
  final asked = {
    if (!st.todayDone)
      for (final it in st.planOf(st.today))
        if (!it.drilled) it.drill.id: it.minutes,
  };
  return {
    for (final MapEntry(key: day, value: (drill, minutes)) in missedPlan(
      st.plan,
      st.sessions,
      st.today,
      owed: st.owed,
      played: st.played,
      left: st.drillsLeft,
    ).entries)
      if (day.compareTo(st.today) <= 0)
        day: (drill, asked[drill.id] ?? minutes),
  };
}

/// What was played of [day]'s drill, as the days ahead say it (kuhy,
/// 2026-12-30, after 13 of its 38 minutes: "NOTHING got granted seemingly (I do
/// not see n minutes played)").
String _played(CoachState st, String day) {
  final n = fillWeek(st.plan, st.sessions, day, st.played)[day]?.$4 ?? 0;
  return n > 0 ? ' ($n′ played)' : '';
}

/// The chips that start [catchUp]'s drills on [store]'s coach, by day; [sheet]:
/// they are in a sheet over [context], which closes first.
Map<String, Widget> catchUpChips(
  BuildContext context,
  CoachStore store, {
  bool sheet = false,
}) {
  final st = store.state!;
  return {
    for (final MapEntry(key: day, value: (drill, minutes)) in catchUp(
      st,
    ).entries)
      day: ActionChip(
        key: ValueKey('${sheet ? 'ahead' : 'catch-up'}-$day-missed'),
        tooltip: 'Start',
        avatar: const Icon(Icons.play_arrow),
        // today is not over: nothing of it is missed yet (kuhy, 2026-12-30:
        // "HOW ... AM I MISSING A WED 30TH december drill if it IS wednesday")
        label: Text(
          '${drill.name} $minutes′'
          '${day.compareTo(st.today) < 0 ? ' missed' : ''}${_played(st, day)}',
        ),
        onPressed: st.active != null
            ? null
            : () async {
                if (sheet) Navigator.pop(context);
                await runAction(
                  context,
                  () => store.act('start', {'drill': drill.id}),
                  done: 'Starting ${drill.name}',
                );
              },
      ),
  };
}
