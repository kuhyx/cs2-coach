/// The spray ladder's rung to do now as one big line on Today while a spray
/// session runs (idea 1797797687-0: he ran mode 1 and mode 2 at 50 % while
/// the ladder wanted mode 3, dot 3, impacts on, and the small text beside
/// the game never said so). The coach reads the rung from the game's logs; it
/// is never asked (kuhy, 2026-12-30).
library;

import 'package:cs2_coach/data/live.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// [live]'s rung, as large as it fits.
class RungLine extends StatelessWidget {
  /// The rung of [live].
  const new(this.live, {super.key});

  /// The running spray session.
  final Live live;

  @override
  Widget build(BuildContext context) => AppCard(
    margin: const EdgeInsets.symmetric(horizontal: AppSpacing.sm),
    child: Center(
      child: FittedBox(
        child: Text(
          live.rung,
          key: const ValueKey('rung-line'),
          maxLines: 1,
          style: Theme.of(context).textTheme.displayLarge,
        ),
      ),
    ),
  );
}
