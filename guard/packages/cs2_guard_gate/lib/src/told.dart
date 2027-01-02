/// The state of the window in the form that it is drawn from.
library;

import 'package:gatelock_window/gatelock_window.dart';

/// Reads what the rules said.
extension Told on Brain {
  /// A word or a sentence.
  String text(String name) => switch (state[name]) {
    final String said => said,
    _ => '',
  };

  /// Whether it is so.
  bool flag(String name) => state[name] == true;

  /// A part of one.
  double part(String name) => switch (state[name]) {
    final num said => said.toDouble().clamp(0, 1),
    _ => 0,
  };

  /// Lines of text.
  List<String> words(String name) => [
    if (state[name] case final List<Object?> lines)
      for (final line in lines) '$line',
  ];

  /// The rows of the drills: id, name, what it takes.
  List<List<String>> get drills => [
    if (state['rows'] case final List<Object?> rows)
      for (final row in rows)
        if (row case [final String id, final String name, final String extra])
          [id, name, extra],
  ];

  /// Where CS2 is; null while it has no window.
  Area? get game => switch (state['cs2']) {
    [final int x, final int y, final int w, final int h] => (
      left: x,
      top: y,
      width: w,
      height: h,
    ),
    _ => null,
  };
}
