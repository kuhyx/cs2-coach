/// Lenient readers for the coach's JSON: a missing or odd field gets a
/// default instead of a crash, so an older or newer coach still shows.
library;

/// [v] as a double, [or] when it is not a number.
double num0(Object? v, [double or = 0]) => v is num ? v.toDouble() : or;

/// [v] as a double, null when it is not a number.
double? numOrNull(Object? v) => v is num ? v.toDouble() : null;

/// [v] as an int, [or] when it is not a number.
int int0(Object? v, [int or = 0]) => v is num ? v.toInt() : or;

/// [v] as text, '' for null.
String str(Object? v) => v == null ? '' : '$v';

/// [v] as a JSON object, empty when it is not one.
Map<String, dynamic> obj(Object? v) => v is Map<String, dynamic> ? v : const {};

/// [v]'s JSON objects, empty when it is not a list.
List<Map<String, dynamic>> objs(Object? v) => [
  if (v is List)
    for (final e in v)
      if (e is Map<String, dynamic>) e,
];

/// [v]'s strings, empty when it is not a list.
List<String> strs(Object? v) => [
  if (v is List)
    for (final e in v) str(e),
];
