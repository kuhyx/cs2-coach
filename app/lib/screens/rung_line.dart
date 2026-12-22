/// The spray ladder's rung to do now as one big line on Today while a spray
/// session runs (idea 1797797687-0: he ran mode 1 and mode 2 at 50 % while
/// the ladder wanted mode 3, dot 3, impacts on, and the small text beside
/// the game never said so). When the ladder's pointer was never set, it asks
/// once for the highest rung he cleared, and the ladder starts there.
library;

import 'package:cs2_coach/data/live.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The sessions already asked for their rung (by start time), so a rebuild
/// or a poll never asks twice.
final Set<double> _asked = {};

/// [live]'s rung, as large as it fits.
class RungLine extends StatefulWidget {
  /// The rung of [live], set through [store].
  const new(this.store, this.live, {super.key});

  /// The coach.
  final CoachStore store;

  /// The running spray session.
  final Live live;

  @override
  State<RungLine> createState() => _RungLineState();
}

class _RungLineState extends State<RungLine> {
  @override
  void initState() {
    super.initState();
    _once();
  }

  @override
  void didUpdateWidget(RungLine old) {
    super.didUpdateWidget(old);
    _once();
  }

  void _once() {
    final live = widget.live;
    if (live.askRung && _asked.add(live.started)) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _ask());
    }
  }

  Future<void> _ask() async {
    final v = await askNumber(
      context,
      title: 'Spray ladder: your rung',
      label: 'Highest rung cleared (0-180)',
      hint: 'Six a bullet time: AK 10% is 1-6, 25% 7-12, 50% 13-18; 0 if none.',
    );
    if (v == null || !mounted) return;
    await runAction(
      context,
      () => widget.store.act('rung', {'value': v.round()}),
      done: 'Rung saved',
    );
  }

  @override
  Widget build(BuildContext context) => GestureDetector(
    onTap: widget.live.askRung ? _ask : null,
    child: Padding(
      padding: const EdgeInsets.all(AppSpacing.md),
      child: Center(
        child: FittedBox(
          child: Text(
            widget.live.rung,
            key: const ValueKey('rung-line'),
            maxLines: 1,
            style: Theme.of(context).textTheme.displayLarge,
          ),
        ),
      ),
    ),
  );
}
