/// The drills on the phone: the list of them, and what opens each.
library;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/phone/lineups_view.dart';
import 'package:cs2_coach/phone/phone_run.dart';
import 'package:cs2_coach/phone/quiz_view.dart';
import 'package:cs2_coach/phone/strafe_view.dart';
import 'package:cs2_coach/screens/callouts_screen.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// Opens [drill], for the plan day [day] when it is played ahead; the plan's
/// minutes are read again after it.
Future<void> openPhoneDrill(
  BuildContext context,
  CoachStore store,
  PhoneDrill drill, {
  String? day,
}) async {
  final run = PhoneRun(store, drill, day: day);
  await Navigator.push(
    context,
    MaterialPageRoute<void>(
      builder: (_) => switch (drill) {
        PhoneDrill.economy || PhoneDrill.damage => PhoneQuizScreen(run),
        PhoneDrill.names => Scaffold(
          appBar: phoneBar(run),
          body: SafeArea(
            top: false,
            child: FitScreen(CalloutsScreen(store, day: day)),
          ),
        ),
        PhoneDrill.smokes || PhoneDrill.flashes => LineupsScreen(run),
        PhoneDrill.strafe => StrafeScreen(run),
      },
    ),
  );
  await store.refresh();
}

/// Opens the phone version of the planned drill [id], or the list of the
/// phone's own when it needs the game (the lock counts those minutes too);
/// for the plan day [day] when it is played ahead.
Future<void> openPhoneFor(
  BuildContext context,
  CoachStore store,
  String id, {
  String? day,
}) => switch (PhoneDrill.versionOf(id)) {
  final version? => openPhoneDrill(context, store, version, day: day),
  null => Navigator.push<void>(
    context,
    MaterialPageRoute(
      builder: (_) => PhoneScreen(store, drills: PhoneDrill.own, day: day),
    ),
  ),
};

/// Today asks nothing more: said instead of a drill.
class DoneToday extends StatelessWidget {
  /// The line.
  const new({super.key});

  @override
  Widget build(BuildContext context) => const Align(
    alignment: Alignment.topLeft,
    child: Row(
      children: [
        Icon(Icons.check_circle, color: AppPalette.success),
        SizedBox(width: AppSpacing.sm),
        Expanded(child: Text('Done for today, nothing left to play.')),
      ],
    ),
  );
}

/// The phone drills with today's minutes.
class PhoneScreen extends StatefulWidget {
  /// The [drills] over [store].
  const new(this.store, {this.drills = PhoneDrill.values, this.day, super.key});

  /// The coach.
  final CoachStore store;

  /// The drills listed: every one, or the phone's own.
  final List<PhoneDrill> drills;

  /// The plan day they are played ahead for, null for today.
  final String? day;

  @override
  State<PhoneScreen> createState() => _PhoneScreenState();
}

class _PhoneScreenState extends State<PhoneScreen> {
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Drills without CS2')),
    body: SafeArea(
      top: false,
      child: FitScreen(
        // today was paid by the drill he comes back from: no other one
        widget.day == null && widget.store.state!.todayDone
            ? const DoneToday()
            : FitList(
                count: widget.drills.length,
                extent: 76,
                item: (context, i) => _row(context, widget.drills[i]),
              ),
      ),
    ),
  );

  Widget _row(BuildContext context, PhoneDrill d) {
    final minutes = widget.store.phoneDay.minutes(d.id, epochNow());
    return ListTile(
      key: ValueKey('phone-${d.id}'),
      leading: Icon(d.icon),
      title: Text(d.title, maxLines: 1, overflow: TextOverflow.ellipsis),
      subtitle: Text(d.how, maxLines: 1, overflow: TextOverflow.ellipsis),
      trailing: minutes == 0 ? null : Text('$minutes′ today'),
      onTap: () async {
        await openPhoneDrill(context, widget.store, d, day: widget.day);
        if (mounted) setState(() {});
      },
    );
  }
}

/// The button on a planned drill's row: its phone version, or the phone's own
/// drills when it needs the game (the lock counts those minutes too).
class PhoneDrillButton extends StatelessWidget {
  /// For the planned drill [id] over [store].
  const new(this.store, this.id, {super.key});

  /// The coach.
  final CoachStore store;

  /// The planned drill's id.
  final String id;

  @override
  Widget build(BuildContext context) => IconButton(
    key: ValueKey('phone-start-$id'),
    tooltip: PhoneDrill.versionOf(id) != null
        ? 'Play it here, without CS2'
        : 'Play a phone drill instead, without CS2',
    icon: const Icon(Icons.phone_android),
    onPressed: () => openPhoneFor(context, store, id),
  );
}

/// The button to every phone drill, for Today's header.
class PhoneButton extends StatelessWidget {
  /// The button over [store].
  const new(this.store, {super.key});

  /// The coach.
  final CoachStore store;

  @override
  Widget build(BuildContext context) => IconButton(
    key: const ValueKey('phone-drills'),
    tooltip: 'Every drill without CS2',
    icon: const Icon(Icons.quiz_outlined),
    onPressed: () => Navigator.push(
      context,
      MaterialPageRoute<void>(builder: (_) => PhoneScreen(store)),
    ),
  );
}
