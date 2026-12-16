/// A map's radar transform (coach/radar.py, /api/radar).
library;

/// Where the 1024 px radar image sits in the world.
class Overview {
  /// A radar whose top left corner is world ([posX], [posY]).
  const Overview(this.posX, this.posY, this.scale, {this.lowerBelow});

  /// Reads one map of /api/radar.
  factory Overview.fromJson(Map<String, dynamic> json) => Overview(
    (json['pos_x'] as num).toDouble(),
    (json['pos_y'] as num).toDouble(),
    (json['scale'] as num).toDouble(),
    lowerBelow: (json['lower_below'] as num?)?.toDouble(),
  );

  /// World x of the image's left edge.
  final double posX;

  /// World y of the image's top edge.
  final double posY;

  /// World units per pixel.
  final double scale;

  /// Below this z a point is on the lower floor's radar (nuke, vertigo).
  final double? lowerBelow;

  /// The image pixel of world point ([x], [y]).
  (double, double) toPixel(double x, double y) =>
      ((x - posX) / scale, (posY - y) / scale);

  /// Whether height [z] is on the lower floor.
  bool isLower(double z) => lowerBelow != null && z < lowerBelow!;
}
