/// Screens that fit the phone without scrolling: rows paged sideways (the
/// design system's FitGrid, one column) and details in a bottom sheet.
library;

import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// [child] laid out on at least [minWidth] x [minHeight] and shrunk evenly
/// onto a smaller box, so a screen made for the phone still fits a shorter
/// or narrower one instead of running off its bottom (kuhy, 2026-12-17:
/// "on app I still need to scroll").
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
      if (w >= minWidth && h >= minHeight) return child;
      final s = w / minWidth < h / minHeight ? w / minWidth : h / minHeight;
      return FittedBox(
        alignment: Alignment.topCenter,
        child: SizedBox(width: w / s, height: h / s, child: child),
      );
    },
  );
}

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
    labelHeight: extent,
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
        ...children,
      ],
    ),
  ),
);
