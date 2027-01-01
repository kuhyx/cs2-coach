/// The top-down tactical view of one moment of a round: players with their
/// view cones and recent paths, grenades while they last, kills and the
/// bomb, drawn over the map's 1024 px radar image.
library;

import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:cs2_coach/data/overview.dart';
import 'package:cs2_coach/data/replay.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The T side's color (CS2's own yellow-orange).
// wcag-ok: on a dark picture, alike in both themes
const Color tColor = AppPalette.warning;

/// The CT side's color (CS2's own blue).
const ctColor = Color(0xFF5B9BE6);

/// [side]'s color.
Color sideColor(String? side) => side == 'CT' ? ctColor : tColor;

/// How long each grenade kind shows after its burst, in seconds.
const nadeSeconds = {
  'smoke': 18.0,
  'fire': 7.0,
  'flash': 1.0,
  'he': 1.0,
  'decoy': 3.0,
};

/// Each grenade kind's radius in world units and its color.
const nadeLook = {
  'smoke': (144.0, Color(0xB3D9D9D9)),
  'fire': (120.0, Color(0x99E2585F)),
  'flash': (90.0, Color(0xCCFFFFFF)),
  'he': (110.0, Color(0x99E0A63C)),
  'decoy': (40.0, Color(0x80AAA09A)),
};

/// How many seconds of path trail behind each player.
const trailSeconds = 3.0;

/// Paints [round] of [replay] at [t] seconds on a radar of [overview].
class MapPainter extends CustomPainter {
  /// A painter; [lower] draws the lower floor's players solid.
  const new({
    required this.replay,
    required this.round,
    required this.t,
    required this.overview,
    this.lower = false,
    this.names = true,
  });

  /// The match.
  final Replay replay;

  /// The round shown.
  final ReplayRound round;

  /// Seconds into it.
  final double t;

  /// The radar transform.
  final Overview overview;

  /// The lower floor's radar is shown.
  final bool lower;

  /// Names next to the players.
  final bool names;

  @override
  void paint(Canvas canvas, Size size) {
    final k = size.width / 1024;
    Offset px(double x, double y) {
      final (u, v) = overview.toPixel(x, y);
      return Offset(u * k, v * k);
    }

    double faded(double z) => overview.isLower(z) == lower ? 1 : 0.3;

    _nades(canvas, px, k);
    _bomb(canvas, px, k);
    _kills(canvas, px, k);
    for (final MapEntry(key: id, value: side) in round.teams.entries) {
      final pose = replay.poseAt(round, id, t);
      if (pose == null) continue;
      final color = sideColor(side).withValues(alpha: faded(pose.z));
      _trail(canvas, px, id, color, k);
      _player(canvas, px(pose.x, pose.y), pose, color, k, id);
    }
  }

  void _nades(Canvas canvas, Offset Function(double, double) px, double k) {
    for (final n in round.nades) {
      final age = t - n.t;
      final last = nadeSeconds[n.kind] ?? 1;
      if (age < 0 || age > last) continue;
      final (radius, color) = nadeLook[n.kind] ?? nadeLook['decoy']!;
      final grow = n.kind == 'smoke' ? math.min(1, age / 1.5 + 0.2) : 1.0;
      final r = radius / overview.scale * k * grow;
      final at = px(n.at[0], n.at[1]);
      final fade = n.kind == 'smoke' || n.kind == 'fire' ? 1.0 : 1 - age / last;
      canvas
        ..drawCircle(
          at,
          r,
          Paint()..color = color.withValues(alpha: color.a * fade),
        )
        ..drawCircle(
          at,
          r,
          Paint()
            ..style = PaintingStyle.stroke
            ..strokeWidth = 1.5 * k
            ..color = sideColor(round.teams[n.by]).withValues(alpha: fade),
        );
    }
  }

  void _bomb(Canvas canvas, Offset Function(double, double) px, double k) {
    final planted = round.bomb.where((b) => b.what == 'planted' && b.t <= t);
    if (planted.isEmpty || planted.last.at == null) return;
    final at = px(planted.last.at![0], planted.last.at![1]);
    final ended = round.bomb.any((b) => b.what != 'planted' && b.t <= t);
    final pulse = ended ? 1.0 : 0.6 + 0.4 * math.sin(t * 6).abs();
    canvas.drawRect(
      Rect.fromCenter(center: at, width: 12 * k, height: 12 * k),
      // wcag-ok: on a dark picture, alike in both themes
      Paint()..color = AppPalette.danger.withValues(alpha: pulse),
    );
    // wcag-ok: on a dark picture, alike in both themes
    _label(canvas, at.translate(8 * k, -6 * k), 'C4', AppPalette.danger, k);
  }

  void _kills(Canvas canvas, Offset Function(double, double) px, double k) {
    for (final kill in round.kills) {
      final age = t - kill.t;
      if (age < 0 || kill.v == null) continue;
      final v = px(kill.v![0], kill.v![1]);
      final mine = kill.victim == replay.player;
      // wcag-ok: on a dark picture, alike in both themes
      final color = mine ? AppPalette.danger : AppPalette.mutedOnDark;
      if (age < 2 && kill.k != null) {
        canvas.drawLine(
          px(kill.k![0], kill.k![1]),
          v,
          Paint()
            ..strokeWidth = 2 * k
            // wcag-ok: on a dark picture, alike in both themes
            ..color = AppPalette.danger.withValues(alpha: 1 - age / 2),
        );
      }
      final paint = Paint()
        ..strokeWidth = 2.5 * k
        ..color = color;
      final d = 5 * k;
      canvas
        ..drawLine(v.translate(-d, -d), v.translate(d, d), paint)
        ..drawLine(v.translate(-d, d), v.translate(d, -d), paint);
    }
  }

  void _trail(
    Canvas canvas,
    Offset Function(double, double) px,
    String id,
    Color color,
    double k,
  ) {
    final samples = round.pos[id]!;
    final now = (t / replay.step).floor();
    final from = math.max(0, now - (trailSeconds / replay.step).round());
    final points = [
      for (var i = from; i <= math.min(now, samples.length - 1); i++)
        if (samples[i] case final p?) px(p.x, p.y),
    ];
    if (points.length < 2) return;
    canvas.drawPoints(
      ui.PointMode.polygon,
      points,
      Paint()
        ..strokeWidth = 2 * k
        ..strokeCap = StrokeCap.round
        ..color = color.withValues(alpha: color.a * 0.45),
    );
  }

  void _player(
    Canvas canvas,
    Offset at,
    Pose pose,
    Color color,
    double k,
    String id,
  ) {
    final me = id == replay.player;
    final yaw = -pose.yaw * math.pi / 180;
    const fov = 0.9;
    final reach = (me ? 70 : 45) * k;
    final cone = Path()
      ..moveTo(at.dx, at.dy)
      ..arcTo(
        Rect.fromCircle(center: at, radius: reach),
        yaw - fov / 2,
        fov,
        false,
      )
      ..close();
    canvas
      ..drawPath(
        cone,
        Paint()
          ..shader = RadialGradient(
            colors: [
              color.withValues(alpha: color.a * 0.55),
              color.withValues(alpha: 0),
            ],
          ).createShader(Rect.fromCircle(center: at, radius: reach)),
      )
      ..drawCircle(at, (me ? 8 : 6.5) * k, Paint()..color = color);
    if (me) {
      canvas.drawCircle(
        at,
        10 * k,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2 * k
          ..color = Colors.white.withValues(alpha: color.a),
      );
    }
    final hp = pose.hp.clamp(0, 100) / 100;
    canvas.drawLine(
      at.translate(-7 * k, 11 * k),
      at.translate((-7 + 14 * hp) * k, 11 * k),
      Paint()
        ..strokeWidth = 2 * k
        // wcag-ok: on a dark picture, alike in both themes
        ..color = (hp > 0.5 ? AppPalette.success : AppPalette.danger)
            .withValues(alpha: color.a),
    );
    if (names) {
      _label(
        canvas,
        at.translate(10 * k, -16 * k),
        replay.names[id] ?? id,
        Colors.white.withValues(alpha: color.a),
        k,
      );
    }
  }

  static void _label(
    Canvas canvas,
    Offset at,
    String text,
    Color color,
    double k,
  ) {
    TextPainter(
        text: TextSpan(
          text: text,
          style: TextStyle(
            color: color,
            fontSize: 11 * k,
            fontWeight: FontWeight.w600,
            shadows: const [Shadow(blurRadius: 2)],
          ),
        ),
        textDirection: TextDirection.ltr,
      )
      ..layout()
      ..paint(canvas, at);
  }

  @override
  bool shouldRepaint(MapPainter old) =>
      old.t != t ||
      old.round != round ||
      old.lower != lower ||
      old.names != names ||
      old.overview != overview;
}
