/// Screens that fit the phone without scrolling: rows paged sideways (the
/// design system's FitGrid, one column) and details in a bottom sheet.
library;

import 'dart:math' as math;

import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// [child] laid out on at least [minWidth] x [minHeight] and shrunk evenly
/// onto a smaller box, so a screen made for the phone still fits a shorter
/// or narrower one instead of running off its bottom (kuhy, 2026-12-17:
/// "on app I still need to scroll"). With a bigger system font the screen keeps
/// the text's size and scrolls instead (WCAG 1.4.4).
class FitScreen extends StatelessWidget {
  /// [child] fitted.
  const new(this.child, {this.minWidth = 360, this.minHeight = 584, super.key});

  /// The screen.
  final Widget child;

  /// The narrowest width [child] is laid out on.
  final double minWidth;

  /// The shortest height [child] is laid out on.
  final double minHeight;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, box) {
      final (w, h) = (box.maxWidth, box.maxHeight);
      final scale = textScaleOf(context);
      if (scale > 1) {
        return SingleChildScrollView(
          child: SizedBox(
            width: w,
            // big text also wraps onto more lines, hence the quarter
            height: math.max(h, minHeight * scale * 1.25),
            child: child,
          ),
        );
      }
      if (w >= minWidth && h >= minHeight) return child;
      final s = w / minWidth < h / minHeight ? w / minWidth : h / minHeight;
      return FittedBox(
        alignment: Alignment.topCenter,
        child: SizedBox(width: w / s, height: h / s, child: child),
      );
    },
  );
}

/// How many times bigger than designed the system asks the text to be.
double textScaleOf(BuildContext context) =>
    MediaQuery.textScalerOf(context).scale(14) / 14;

/// [count] rows of [extent] px, as many as the height holds; the rest on
/// further pages, swiped sideways.
class FitList extends StatelessWidget {
  /// The list of [count] rows built by [item].
  const new({
    required this.count,
    required this.extent,
    required this.item,
    super.key,
  });

  /// How many rows.
  final int count;

  /// One row's height.
  final double extent;

  /// Builds row i.
  final IndexedWidgetBuilder item;

  @override
  Widget build(BuildContext context) => FitGrid(
    itemCount: count,
    itemBuilder: item,
    columns: 1,
    minSquare: 0,
    labelHeight: extent * math.max(1, textScaleOf(context)),
    spacing: 0,
    padding: EdgeInsets.zero,
  );
}

/// A bottom sheet titled [title] with [children].
Future<void> showSheet(
  BuildContext context,
  String title,
  List<Widget> children,
) => showModalBottomSheet<void>(
  context: context,
  isScrollControlled: true,
  useSafeArea: true,
  showDragHandle: true,
  builder: (context) => Padding(
    padding: const EdgeInsets.fromLTRB(
      AppSpacing.md,
      0,
      AppSpacing.md,
      AppSpacing.md,
    ),
    child: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(title, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: AppSpacing.sm),
        // what does not fit under big text, or a long list, scrolls
        Flexible(
          child: SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: children,
            ),
          ),
        ),
      ],
    ),
  ),
);
