/// Claude's marked moments in a session video (coach/moments.py).
library;

/// One shape drawn over the video; coordinates are fractions of the frame.
class MomentShape {
  /// A shape of [kind] (rect, circle, arrow, point) with its [values].
  const MomentShape(this.kind, this.values, this.label);

  /// Reads one shape of the coach's JSON.
  factory MomentShape.fromJson(Map<String, dynamic> json) => MomentShape(
    '${json['kind']}',
    {
      for (final MapEntry(:key, :value) in json.entries)
        if (value is num) key: value.toDouble(),
    },
    '${json['label'] ?? ''}',
  );

  /// rect, circle, arrow or point.
  final String kind;

  /// x, y and the kind's own keys (w, h; r; x2, y2).
  final Map<String, double> values;

  /// The text next to it.
  final String label;
}

/// A time in the video with what to see there.
class Moment {
  /// A moment at [seconds] into the video.
  const Moment(this.seconds, this.title, this.text, this.shapes);

  /// Reads one moment of the coach's JSON.
  factory Moment.fromJson(Map<String, dynamic> json) => Moment(
    (json['t'] as num? ?? 0).toDouble(),
    '${json['title'] ?? ''}',
    '${json['text'] ?? ''}',
    [
      for (final s in json['shapes'] as List<dynamic>? ?? const [])
        MomentShape.fromJson(s as Map<String, dynamic>),
    ],
  );

  /// Seconds into the video.
  final double seconds;

  /// A short title.
  final String title;

  /// What to see.
  final String text;

  /// What is drawn over the frame.
  final List<MomentShape> shapes;
}
