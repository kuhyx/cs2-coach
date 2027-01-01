/// A map that is pointed at by a tap, or by the keys.
library;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

/// [child], a square map, where a tap picks a point. With the keyboard the
/// arrows move a ring over it (Shift: in small steps) and Enter or Space
/// picks the point under the ring (WCAG 2.1.3).
class MapPick extends StatefulWidget {
  /// [child] picked on with [onPick].
  const new({required this.onPick, required this.child, super.key});

  /// The picked point, in [child]'s own pixels.
  final ValueChanged<Offset> onPick;

  /// The map.
  final Widget child;

  @override
  State<MapPick> createState() => _MapPickState();
}

class _MapPickState extends State<MapPick> {
  static const _moves = {
    'Arrow Left': Offset(-1, 0),
    'Arrow Right': Offset(1, 0),
    'Arrow Up': Offset(0, -1),
    'Arrow Down': Offset(0, 1),
  };

  /// The ring, as a share of the width and height.
  Offset _at = const Offset(0.5, 0.5);
  bool _focused = false;

  KeyEventResult _key(KeyEvent event, Size size) {
    if (event is KeyUpEvent) return KeyEventResult.ignored;
    final move = _moves[event.logicalKey.keyLabel];
    if (move != null) {
      final step = HardwareKeyboard.instance.isShiftPressed ? 0.005 : 0.025;
      final to = _at + move * step;
      setState(() => _at = Offset(to.dx.clamp(0, 1), to.dy.clamp(0, 1)));
      return KeyEventResult.handled;
    }
    if (event.logicalKey == LogicalKeyboardKey.enter ||
        event.logicalKey == LogicalKeyboardKey.space) {
      widget.onPick(Offset(_at.dx * size.width, _at.dy * size.height));
      return KeyEventResult.handled;
    }
    return KeyEventResult.ignored;
  }

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, box) => MergeSemantics(
      child: Semantics(
        label: 'Map: arrows move, Enter picks',
        child: Focus(
          onFocusChange: (on) => setState(() => _focused = on),
          onKeyEvent: (_, event) => _key(event, box.biggest),
          child: GestureDetector(
            onTapUp: (d) => widget.onPick(d.localPosition),
            child: CustomPaint(
              foregroundPainter: _focused
                  ? _Ring(_at, Theme.of(context).colorScheme.primary)
                  : null,
              child: widget.child,
            ),
          ),
        ),
      ),
    ),
  );
}

/// The frame of the focused map and the ring at [at].
class _Ring extends CustomPainter {
  new(this.at, this.color);

  final Offset at;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    Paint stroke(Color c, double width) => Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = width
      ..color = c;
    final point = Offset(at.dx * size.width, at.dy * size.height);
    canvas
      ..drawRect(Offset.zero & size, stroke(color, 3))
      // wcag-ok: a dark rim keeps the ring visible on any radar picture
      ..drawCircle(point, 10, stroke(Colors.black, 6))
      ..drawCircle(point, 10, stroke(color, 3));
  }

  @override
  bool shouldRepaint(_Ring old) => old.at != at || old.color != color;
}
