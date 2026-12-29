/// The drills on the phone: the list of them, and what opens each.
library;

import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/phone/height_view.dart';
import 'package:cs2_coach/phone/lineups_view.dart';
import 'package:cs2_coach/phone/phone_run.dart';
import 'package:cs2_coach/phone/quiz_view.dart';
import 'package:cs2_coach/phone/strafe_view.dart';
import 'package:cs2_coach/screens/callouts_screen.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/fit.dart';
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
          body: SafeArea(top: false, child: FitScreen(CalloutsScreen(store))),
        ),
        PhoneDrill.smokes || PhoneDrill.flashes => LineupsScreen(run),
        PhoneDrill.strafe => StrafeScreen(run),
        PhoneDrill.height => HeightScreen(run),
      },
    ),
  );
  await store.refresh();
}

/// Every phone drill with today's minutes.
class PhoneScreen extends StatefulWidget {
  /// The drills over [store].
  const new(this.store, {super.key});

  /// The coach.
  final CoachStore store;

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
        FitList(
          count: PhoneDrill.values.length,
          extent: 76,
          item: (context, i) => _row(context, PhoneDrill.values[i]),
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
        await openPhoneDrill(context, widget.store, d);
        if (mounted) setState(() {});
      },
    );
  }
}

/// The button on a planned drill's row that plays its phone version.
class PhoneDrillButton extends StatelessWidget {
  /// Plays [drill] over [store].
  const new(this.store, this.drill, {super.key});

  /// The coach.
  final CoachStore store;

  /// The phone version.
  final PhoneDrill drill;

  @override
  Widget build(BuildContext context) => IconButton(
    key: ValueKey('phone-start-${drill.id}'),
    tooltip: 'Play it here, without CS2',
    visualDensity: VisualDensity.compact,
    icon: const Icon(Icons.phone_android),
    onPressed: () => openPhoneDrill(context, store, drill),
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
