/// Small pieces every screen uses: running an action with feedback, asking
/// for a number, a titled card.
library;

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/offline/outbox.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';

/// Padding that keeps the floating back button off a page's content: only a
/// system with no way back of its own (a window, a web page) gets the button.
EdgeInsets backRoom() =>
    !kIsWeb && defaultTargetPlatform == TargetPlatform.android
    ? EdgeInsets.zero
    : AppPage.room;

/// The coach's error codes in words (coach/launch.py's PracticeError codes).
const errorText = {
  'subscribe': 'Subscribe',
  'downloading': 'Downloading…',
  'restart': '✗ Restart',
  'busy': 'Busy',
  'unverified': 'Unverified',
  'noscore': '✗ Reps',
  'nocfg': '✗ Demo',
  'none': 'Idle',
  'ahead': 'Unavailable',
  'drilled': '✓ → Ranked',
  'paid': 'Paid',
  'aborted': 'Aborted',
  'app token': '✗ Token',
};

/// What [e] means for kuhy; a busy names the drill that runs (its detail).
String describe(CoachApiException e) {
  final text = errorText[e.message];
  final detail = e.detail;
  if (e.message == 'busy' && detail is String && detail.isNotEmpty) {
    return '$text: $detail';
  }
  return text ?? (e.status == 0 ? e.message : 'Failed: ${e.message}');
}

/// Runs [call]; shows [done] when it worked, the reason when not.
Future<bool> runAction(
  BuildContext context,
  Future<void> Function() call, {
  String? done,
}) async {
  var shown = done;
  try {
    await call();
  } on QueuedAction catch (e) {
    // kept on the phone: it is his work all the same, the coach gets it later
    shown = '$e';
  } on CoachApiException catch (e) {
    if (context.mounted) showError(context, describe(e));
    return false;
  }
  if (shown != null && context.mounted) showToast(context, shown);
  return true;
}

/// Asks for a number; null when cancelled.
Future<double?> askNumber(
  BuildContext context, {
  required String title,
  required String label,
  String? hint,
  Widget? note,
  double? initial,
}) {
  final field = TextEditingController(
    text: initial == null ? '' : _fmt(initial),
  );
  return showDialog<double>(
    context: context,
    builder: (context) {
      void save() => Navigator.pop(context, double.tryParse(field.text));
      return AlertDialog(
        title: Text(title),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (hint != null) ...[
              Text(hint),
              const SizedBox(height: AppSpacing.md),
            ],
            if (note != null) ...[note, const SizedBox(height: AppSpacing.md)],
            TextField(
              key: const ValueKey('number'),
              controller: field,
              autofocus: true,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              decoration: InputDecoration(labelText: label),
              onSubmitted: (_) => save(),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          FilledButton(onPressed: save, child: const Text('Save')),
        ],
      );
    },
  );
}

String _fmt(double v) => v == v.roundToDouble() ? '${v.round()}' : '$v';

/// [v] without a needless .0, with [digits] decimals at most.
String fmt(double? v, [int digits = 1]) =>
    v == null ? '–' : _fmt(double.parse(v.toStringAsFixed(digits)));

/// [minutes] as hours and minutes, "1h 55m" (kuhy, 2026-12-30: "dor pthose
/// weird fractions and just ouse 1hr and 55m").
String hm(num minutes) {
  final all = minutes.round();
  final (h, m) = (all ~/ 60, all % 60);
  return [if (h > 0) '${h}h', if (m > 0 || h == 0) '${m}m'].join(' ');
}

/// A card with a [title], an optional [trailing] action and [children].
class Section extends StatelessWidget {
  /// A titled card; [fill] stretches it to the height it is given (for an
  /// Expanded child).
  const new(
    this.title, {
    required this.children,
    this.trailing,
    this.fill = false,
    super.key,
  });

  /// Whether it fills its height.
  final bool fill;

  /// The heading.
  final String title;

  /// Next to the heading.
  final Widget? trailing;

  /// The content.
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => AppCard(
    margin: const EdgeInsets.symmetric(
      horizontal: AppSpacing.sm,
      vertical: AppSpacing.xs,
    ),
    padding: const EdgeInsets.fromLTRB(
      AppSpacing.md,
      AppSpacing.sm,
      AppSpacing.md,
      AppSpacing.sm,
    ),
    child: Column(
      mainAxisSize: fill ? MainAxisSize.max : MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // The buttons take a line of their own when the text is big.
        SizedBox(
          width: double.infinity,
          child: Wrap(
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Text(
                title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: Theme.of(context).textTheme.titleMedium,
              ),
              ?trailing,
            ],
          ),
        ),
        const SizedBox(height: AppSpacing.xs),
        ...children,
      ],
    ),
  );
}

/// Nothing to show: what is missing as an icon, and one word.
class Empty extends StatelessWidget {
  /// [icon] beside [word].
  const new(this.icon, this.word, {super.key});

  /// What is missing.
  final IconData icon;

  /// One word.
  final String word;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Icon(icon),
      const SizedBox(width: AppSpacing.sm),
      Text(word),
    ],
  );
}

/// Today asks nothing more: said instead of a drill.
class DoneToday extends StatelessWidget {
  /// The line; [bank]: the day's minutes his bank paid (kuhy, 2026-12-30: "it
  /// SAID that I DO HAVE to do a drill today so what hpapened to it?").
  const new({this.bank = 0, super.key});

  /// Minutes played on earlier days that paid today.
  final int bank;

  @override
  Widget build(BuildContext context) => Align(
    alignment: Alignment.topLeft,
    child: Wrap(
      spacing: AppSpacing.lg,
      children: [
        _part(Icons.check_circle, 'Done', color: context.statusColors.success),
        if (bank > 0) _part(Icons.savings_outlined, 'Banked ${hm(bank)}'),
      ],
    ),
  );

  static Widget _part(IconData icon, String text, {Color? color}) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Icon(icon, color: color),
      const SizedBox(width: AppSpacing.sm),
      Text(text),
    ],
  );
}
