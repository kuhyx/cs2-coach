/// A session's video with Claude's marked moments: the marks drawn over the
/// frame while they are due, ticks on the scrubber, the next one to jump to.
library;

import 'dart:async';

import 'package:cs2_coach/data/moment.dart';
import 'package:cs2_coach/map/replay_view.dart';
import 'package:cs2_coach/services/app_player.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:cs2_coach/video/moment_painter.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

/// How long the controls stay up while playing.
const controlsShow = Duration(seconds: 3);

/// Plays [uri] with [moments] marked, over the whole box.
class ReviewVideo extends StatefulWidget {
  /// A video of [uri], fetched with [headers], played by a [player] made
  /// once.
  const new({
    required this.player,
    required this.uri,
    required this.headers,
    required this.moments,
    this.length,
    this.onSwipeLeft,
    this.onSwipeAway,
    super.key,
  });

  /// Makes the player (owned and disposed by this widget).
  final AppPlayerFactory player;

  /// The video.
  final Uri uri;

  /// The token header.
  final Map<String, String> headers;

  /// Claude's moments, in time order.
  final List<Moment> moments;

  /// The length the review recorded, until the player knows it.
  final double? length;

  /// A swipe to the left (the review's next tab).
  final VoidCallback? onSwipeLeft;

  /// A swipe down or to the right (leaving the video).
  final VoidCallback? onSwipeAway;

  @override
  State<ReviewVideo> createState() => _ReviewVideoState();
}

class _ReviewVideoState extends State<ReviewVideo> {
  double _pos = 0;
  late double _len = widget.length ?? 0;
  bool _playing = false;
  bool _controls = true;
  double _drag = 0;
  Timer? _hide;
  final _subs = <StreamSubscription<Object>>[];
  late final AppPlayer _player = widget.player();

  @override
  void initState() {
    super.initState();
    final p = _player;
    _subs.addAll([
      p.position.listen((d) => setState(() => _pos = d.inMilliseconds / 1e3)),
      p.duration.listen((d) {
        if (d > Duration.zero) setState(() => _len = d.inMilliseconds / 1e3);
      }),
      p.playing.listen((v) {
        _playing = v;
        _showControls();
      }),
    ]);
    unawaited(p.open(widget.uri, widget.headers));
  }

  @override
  void dispose() {
    _hide?.cancel();
    for (final s in _subs) {
      unawaited(s.cancel());
    }
    unawaited(_player.dispose());
    super.dispose();
  }

  Future<void> _seek(double seconds) =>
      _player.seek(Duration(milliseconds: (seconds * 1e3).round()));

  Future<void> _jump(Moment m) async {
    await _seek(m.seconds < 1 ? 0 : m.seconds - 1);
    await _player.pause();
  }

  /// The controls show while paused and for [controlsShow] after a tap or
  /// the start of play.
  void _showControls() {
    _hide?.cancel();
    setState(() => _controls = true);
    if (_playing) _hide = Timer(controlsShow, () => _setControls(false));
  }

  void _setControls(bool on) {
    if (mounted) setState(() => _controls = on);
  }

  void _dragEnd(
    double offset,
    double velocity,
    VoidCallback? Function(double) pick,
  ) {
    if (offset.abs() < 48 && velocity.abs() < 300) return;
    pick(offset != 0 ? offset : velocity)?.call();
  }

  @override
  Widget build(BuildContext context) {
    final active = activeMoments(widget.moments, _pos);
    final next = nextMoment(widget.moments, _pos);
    final p = _player;
    final max = _len <= 0 ? 1.0 : _len;
    const shade = Color(0xAA000000);
    const white = TextStyle(color: Colors.white);
    // The video takes the whole screen; one moment's title on it, the next
    // moment and the controls over its bottom (kuhy, 2026-12-17: "make it
    // take ALL the space so we can see what's going on").
    // On the desktop the keys too: Esc leaves like a swipe away, Space
    // plays and pauses (a mouse drag is the swipe).
    return CallbackShortcuts(
      bindings: {
        const SingleActivator(LogicalKeyboardKey.escape): () =>
            widget.onSwipeAway?.call(),
        const SingleActivator(LogicalKeyboardKey.space): () =>
            unawaited(_playing ? p.pause() : p.play()),
      },
      child: Focus(
        autofocus: true,
        child: Stack(
          fit: StackFit.expand,
          children: [
            GestureDetector(
              behavior: HitTestBehavior.opaque,
              onHorizontalDragStart: (_) => _drag = 0,
              onHorizontalDragUpdate: (d) => _drag += d.delta.dx,
              onHorizontalDragEnd: (d) => _dragEnd(
                _drag,
                d.primaryVelocity ?? 0,
                (dx) => dx < 0 ? widget.onSwipeLeft : widget.onSwipeAway,
              ),
              onVerticalDragStart: (_) => _drag = 0,
              onVerticalDragUpdate: (d) => _drag += d.delta.dy,
              onVerticalDragEnd: (d) => _dragEnd(
                _drag,
                d.primaryVelocity ?? 0,
                (dy) => dy > 0 ? widget.onSwipeAway : null,
              ),
              child: AppTap(
                label: 'Show or hide the controls',
                onTap: () => _controls ? _setControls(false) : _showControls(),
                child: ColoredBox(
                  color: Colors.black,
                  child: Center(
                    child: AspectRatio(
                      aspectRatio: 16 / 9,
                      child: LayoutBuilder(
                        builder: (context, box) => Stack(
                          fit: StackFit.expand,
                          children: [
                            p.buildSurface(),
                            CustomPaint(
                              painter: MomentPainter([
                                for (final m in active) ...m.shapes,
                              ]),
                            ),
                            if (active.isNotEmpty)
                              Positioned(
                                top: box.maxHeight * 0.1,
                                left: box.maxWidth * 0.2,
                                right: box.maxWidth * 0.2,
                                child: Center(
                                  child: AppTap(
                                    onTap: () {
                                      unawaited(p.pause());
                                      unawaited(
                                        showSheet(context, active.last.title, [
                                          Text(active.last.text),
                                        ]),
                                      );
                                    },
                                    child: Text(
                                      active.last.title,
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: white.copyWith(
                                        backgroundColor: shade,
                                      ),
                                    ),
                                  ),
                                ),
                              ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ),
            if (_controls)
              Positioned(
                left: 0,
                right: 0,
                bottom: 0,
                child: ColoredBox(
                  color: shade,
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      if (next != null)
                        Align(
                          alignment: Alignment.centerLeft,
                          child: TextButton(
                            onPressed: () => _jump(next),
                            child: Text(
                              'Next ${clock(next.seconds)} · ${next.title}',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: white,
                            ),
                          ),
                        ),
                      // big text: the time has a line of its own
                      if (textScaleOf(context) > 1)
                        Text(
                          '${clock(_pos)} / ${clock(_len)}',
                          textAlign: TextAlign.end,
                          style: white,
                        ),
                      Row(
                        children: [
                          IconButton(
                            tooltip: _playing ? 'Pause' : 'Play',
                            color: Colors.white,
                            icon: Icon(
                              _playing ? Icons.pause : Icons.play_arrow,
                            ),
                            onPressed: _playing ? p.pause : p.play,
                          ),
                          Expanded(
                            child: Stack(
                              alignment: Alignment.center,
                              children: [
                                Positioned.fill(
                                  child: IgnorePointer(
                                    child: CustomPaint(
                                      painter: MomentTicks(widget.moments, max),
                                    ),
                                  ),
                                ),
                                Slider(
                                  value: _pos.clamp(0, max),
                                  max: max,
                                  onChanged: (v) {
                                    _showControls();
                                    unawaited(_seek(v));
                                  },
                                ),
                              ],
                            ),
                          ),
                          if (textScaleOf(context) <= 1)
                            Text(
                              '${clock(_pos)} / ${clock(_len)}',
                              style: white,
                            ),
                          const SizedBox(width: AppSpacing.md),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// The first of [moments] after [seconds] (not the one showing now).
Moment? nextMoment(List<Moment> moments, double seconds) {
  Moment? next;
  for (final m in moments) {
    if (m.seconds - 0.5 > seconds &&
        (next == null || m.seconds < next.seconds)) {
      next = m;
    }
  }
  return next;
}

/// The moments as red ticks along the scrubber.
class MomentTicks extends CustomPainter {
  /// Ticks of [moments] on a video of [length] seconds.
  const new(this.moments, this.length);

  /// The moments.
  final List<Moment> moments;

  /// The video's length.
  final double length;

  @override
  void paint(Canvas canvas, Size size) {
    const inset = 24.0;
    final w = size.width - 2 * inset;
    final paint = Paint()
      ..strokeWidth = 3
      // wcag-ok: on a dark picture, alike in both themes
      ..color = AppPalette.danger;
    for (final m in moments) {
      final x = inset + w * (m.seconds / length).clamp(0, 1);
      canvas.drawLine(
        Offset(x, size.height / 2 - 12),
        Offset(x, size.height / 2 - 4),
        paint,
      );
    }
  }

  @override
  bool shouldRepaint(MomentTicks old) =>
      old.length != length || old.moments != moments;
}
