/// Claude's read of his round review (coach/roundreview.py): whether his
/// read and his plan are a good idea, and what to correct (kuhy,
/// 2026-12-19: "are my thoughts and answers going anywhere? Is Claude
/// reading them, for example to say if they are a good idea?").
library;

import 'package:cs2_coach/data/round_review.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// Shown while Claude reads a review.
const readingIt = 'Claude is reading your review…';

/// One line of [f] for a round's list entry.
String feedbackLine(RoundFeedback f) => f.pending
    ? readingIt
    : f.done
    ? 'Claude: ${f.feedback}'
    : 'Claude could not read this review.';

/// Claude's read of a review, or that it is still reading it.
class ReviewFeedback extends StatelessWidget {
  /// Shows [feedback].
  const new(this.feedback, {super.key});

  /// The read.
  final RoundFeedback feedback;

  @override
  Widget build(BuildContext context) {
    final f = feedback;
    final mutedColor = Theme.of(context).colorScheme.onSurfaceVariant;
    final muted = TextStyle(color: mutedColor);
    if (f.pending) {
      return Row(
        key: const ValueKey('feedback-pending'),
        children: [
          Icon(Icons.hourglass_top, size: 16, color: mutedColor),
          const SizedBox(width: AppSpacing.sm),
          Expanded(child: Text(readingIt, style: muted)),
        ],
      );
    }
    if (!f.done) {
      return Text(
        'Claude could not read this review.',
        key: const ValueKey('feedback-failed'),
        style: muted,
      );
    }
    return Column(
      key: const ValueKey('feedback-done'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          'Claude on your review',
          style: Theme.of(context).textTheme.titleSmall,
        ),
        if (f.feedback.isNotEmpty) Text(f.feedback),
        if (f.read.isNotEmpty) Text('Your read: ${f.read}'),
        if (f.plan.isNotEmpty) Text('Your plan: ${f.plan}'),
        for (final c in f.corrections) Text('• $c'),
        for (final l in f.lessons) Text('Next game: $l'),
        for (final d in f.drills) Text('For the drills: $d', style: muted),
      ],
    );
  }
}
