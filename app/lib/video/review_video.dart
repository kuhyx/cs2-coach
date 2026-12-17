/// A session's video with Claude's marked moments: the marks drawn over the
/// frame while they are due, ticks on the scrubber, a list to jump to.
library;

import 'dart:async';

import 'package:cs2_coach/data/moment.dart';
import 'package:cs2_coach/map/replay_view.dart';
import 'package:cs2_coach/services/app_player.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:cs2_coach/video/moment_painter.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// Plays [uri] with [moments] marked.
class ReviewVideo extends StatefulWidget {
  /// A video of [uri], fetched with [headers], played by a [player] made
  /// once.
  const new({
    required this.player,
    required this.uri,
    required this.headers,
    required this.moments,
    this.length,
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

  @override
  State<ReviewVideo> createState() => _ReviewVideoState();
}

class _ReviewVideoState extends State<ReviewVideo> {
  double _pos = 0;
  late double _len = widget.length ?? 0;
  bool _playing = false;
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
      p.playing.listen((v) => setState(() => _playing = v)),
    ]);
    unawaited(p.open(widget.uri, widget.headers));
  }

  @override
  void dispose() {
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

  @override
  Widget build(BuildContext context) {
    final active = activeMoments(widget.moments, _pos);
    final p = _player;
    final max = _len <= 0 ? 1.0 : _len;
    // The video at most 60 % of the height, so the moments still show.
    return LayoutBuilder(
      builder: (context, box) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SizedBox(
            height: (box.maxWidth * 9 / 16).clamp(0, box.maxHeight * 0.6),
            child: Center(
              child: AspectRatio(
                aspectRatio: 16 / 9,
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    ColoredBox(color: Colors.black, child: p.buildSurface()),
                    CustomPaint(
                      painter: MomentPainter([
                        for (final m in active) ...m.shapes,
                      ]),
                    ),
                    if (active.isNotEmpty)
                      Positioned(
                        left: AppSpacing.sm,
                        bottom: AppSpacing.sm,
                        right: AppSpacing.sm,
                        child: Text(
                          active.map((m) => '${m.title}: ${m.text}').join('\n'),
                          style: const TextStyle(
                            color: Colors.white,
                            backgroundColor: Color(0xAA000000),
                          ),
                        ),
                      ),
                  ],
                ),
              ),
            ),
          ),
          Row(
            children: [
              IconButton(
                tooltip: _playing ? 'Pause' : 'Play',
                icon: Icon(_playing ? Icons.pause : Icons.play_arrow),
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
                      onChanged: _seek,
                    ),
                  ],
                ),
              ),
              Text('${clock(_pos)} / ${clock(_len)}'),
              const SizedBox(width: AppSpacing.sm),
            ],
          ),
          Expanded(
            child: FitList(
              count: widget.moments.length,
              extent: 56,
              item: (_, i) {
                final m = widget.moments[i];
                return ListTile(
                  dense: true,
                  selected: active.contains(m),
                  leading: Text(clock(m.seconds)),
                  title: Text(m.title, maxLines: 1),
                  subtitle: Text(
                    m.text,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  onTap: () => _jump(m),
                );
              },
            ),
          ),
        ],
      ),
    );
  }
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
