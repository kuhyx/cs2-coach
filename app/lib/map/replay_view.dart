/// A match's rounds played back on the radar: round picker, play and
/// scrub, speed, floor and names, the kill feed.
library;

import 'dart:typed_data';

import 'package:cs2_coach/data/overview.dart';
import 'package:cs2_coach/data/replay.dart';
import 'package:cs2_coach/map/map_painter.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/scheduler.dart';
import 'package:material_ui/material_ui.dart';

/// m:ss of [seconds].
String clock(double seconds) {
  final s = seconds.floor();
  return '${s ~/ 60}:${(s % 60).toString().padLeft(2, '0')}';
}

/// Drives a [ReplayView] from outside (the round review's stops): seeks it
/// and tells whether it plays.
class ReplayController extends ChangeNotifier {
  _ReplayViewState? _view;

  /// Whether the replay is playing.
  bool get playing => _view?._ticker.isActive ?? false;

  /// Back to the moment's round, [t] seconds from the moment
  /// ([ReplayView.moment], else the round's start), at [speed], playing
  /// when [play].
  void seek(double t, {double speed = 1, bool play = false}) =>
      _view?._go(t, speed, play: play);

  void _changed() => notifyListeners();
}

/// Plays [replay] back over its radar images.
class ReplayView extends StatefulWidget {
  /// A view starting at round index [initialRound].
  const new({
    required this.replay,
    required this.overview,
    required this.image,
    this.lowerImage,
    this.initialRound = 0,
    this.note,
    this.moment,
    this.start = -3,
    this.controller,
    super.key,
  });

  /// The match.
  final Replay replay;

  /// Its radar transform.
  final Overview overview;

  /// The radar image.
  final Uint8List image;

  /// The lower floor's radar image (nuke, vertigo), when there is one.
  final Uint8List? lowerImage;

  /// The round index shown first.
  final int initialRound;

  /// What went wrong in that round: the view opens paused 3 s before his
  /// death there, with this note over the map (kuhy, 2026-12-17: "take me
  /// directly to the round and time where it went wrong or slightly before
  /// with a stop and note").
  final String? note;

  /// Seconds into round [initialRound] of the moment under review; null:
  /// his death there when [note] is set.
  final double? moment;

  /// Where the view opens: seconds from the moment (before it: negative).
  final double start;

  /// Seeks it from outside; read once.
  final ReplayController? controller;

  @override
  State<ReplayView> createState() => _ReplayViewState();
}

class _ReplayViewState extends State<ReplayView>
    with SingleTickerProviderStateMixin {
  late int _round = widget.initialRound.clamp(
    0,
    widget.replay.rounds.length - 1,
  );
  late final Kill? _death = widget.note == null || widget.replay.rounds.isEmpty
      ? null
      : _r.kills.where((k) => k.victim == widget.replay.player).firstOrNull;
  late final double? _at = widget.moment ?? _death?.t;
  late double _t = _at == null ? 0 : (_at + widget.start).clamp(0, _r.length);
  late bool _noted = widget.note != null;
  double _speed = 1;
  bool _lower = false;
  bool _names = true;
  late final Ticker _ticker = createTicker(_tick);
  Duration _last = Duration.zero;

  ReplayRound get _r => widget.replay.rounds[_round];

  void _tick(Duration elapsed) {
    final dt = (elapsed - _last).inMicroseconds / 1e6;
    _last = elapsed;
    setState(() => _t += dt * _speed);
    if (_t >= _r.length) _stop(_r.length);
  }

  void _stop([double? at]) {
    _ticker.stop();
    setState(() => _t = at ?? _t);
    widget.controller?._changed();
  }

  void _play() {
    if (_t >= _r.length) _t = 0;
    _last = Duration.zero;
    _ticker.start();
    setState(() {});
    widget.controller?._changed();
  }

  void _go(double t, double speed, {required bool play}) {
    _ticker.stop();
    final round = widget.initialRound.clamp(0, widget.replay.rounds.length - 1);
    setState(() {
      _round = round;
      _speed = speed;
      _t = ((_at ?? 0) + t).clamp(0, _r.length);
    });
    play ? _play() : widget.controller?._changed();
  }

  @override
  void initState() {
    super.initState();
    widget.controller?._view = this;
  }

  void _pick(int round) {
    _ticker.stop();
    setState(() {
      _round = round;
      _t = 0;
      _noted = false;
    });
  }

  void _seek(double t) {
    _ticker.stop();
    setState(() => _t = t.clamp(0, _r.length));
  }

  @override
  void dispose() {
    if (widget.controller?._view == this) widget.controller?._view = null;
    _ticker.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (widget.replay.rounds.isEmpty) {
      return const EmptyState(
        icon: Icons.map_outlined,
        title: 'Rounds: 0',
        message: '',
      );
    }
    return Column(
      children: [
        _rounds(),
        Expanded(
          child: Stack(
            children: [
              Positioned.fill(child: _map()),
              if (_noted) _note(context),
            ],
          ),
        ),
        _controls(context),
        _feed(),
      ],
    );
  }

  Widget _note(BuildContext context) {
    final at = _death == null ? '' : ' · ☠ ${clock(_death.t)}';
    return Positioned(
      left: AppSpacing.sm,
      right: AppSpacing.sm,
      top: AppSpacing.xs,
      child: AppCard(
        padding: EdgeInsets.zero,
        child: ListTile(
          leading: Icon(
            Icons.error_outline,
            color: context.statusColors.danger,
          ),
          title: Text('${widget.note}$at'),
          trailing: IconButton(
            tooltip: 'Close',
            icon: const Icon(Icons.close),
            onPressed: () => setState(() => _noted = false),
          ),
        ),
      ),
    );
  }

  Widget _rounds() => SizedBox(
    height: 48,
    child: ListView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.sm),
      children: [
        for (final (i, r) in widget.replay.rounds.indexed)
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: AppSpacing.xs),
            child: ChoiceChip(
              key: ValueKey('round-$i'),
              label: Text('${r.number}'),
              selected: i == _round,
              onSelected: (_) => _pick(i),
              avatar: CircleAvatar(
                radius: 5,
                backgroundColor: r.winner == null
                    ? Theme.of(context).colorScheme.onSurfaceVariant
                    : r.winner == r.side
                    ? context.statusColors.success
                    : context.statusColors.danger,
              ),
            ),
          ),
      ],
    ),
  );

  Widget _map() {
    final lower = _lower && widget.lowerImage != null;
    return InteractiveViewer(
      maxScale: 6,
      child: Center(
        child: AspectRatio(
          aspectRatio: 1,
          child: Stack(
            fit: StackFit.expand,
            children: [
              Image.memory(
                lower ? widget.lowerImage! : widget.image,
                fit: BoxFit.fill,
                gaplessPlayback: true,
              ),
              CustomPaint(
                painter: MapPainter(
                  replay: widget.replay,
                  round: _r,
                  t: _t,
                  overview: widget.overview,
                  lower: lower,
                  names: _names,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _controls(BuildContext context) {
    final playing = _ticker.isActive;
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.sm),
      // a second line takes what big text pushes off the first
      child: Wrap(
        alignment: WrapAlignment.end,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          IconButton(
            tooltip: playing ? 'Pause' : 'Play',
            icon: Icon(playing ? Icons.pause : Icons.play_arrow),
            onPressed: playing ? _stop : _play,
          ),
          TextButton(
            onPressed: () =>
                setState(() => _speed = _speed >= 4 ? 1 : _speed * 2),
            child: Text(_speed < 1 ? '$_speed×' : '${_speed.round()}×'),
          ),
          SizedBox(
            width: double.infinity,
            child: Stack(
              alignment: Alignment.center,
              children: [
                Positioned.fill(
                  child: IgnorePointer(
                    child: CustomPaint(
                      painter: TimelinePainter(
                        widget.replay,
                        _r,
                        Theme.of(context),
                      ),
                    ),
                  ),
                ),
                Slider(
                  value: _t.clamp(0, _r.length),
                  max: _r.length <= 0 ? 1 : _r.length,
                  onChanged: _seek,
                ),
              ],
            ),
          ),
          Text('${clock(_t)} / ${clock(_r.length)}'),
          if (widget.lowerImage != null)
            MergeSemantics(
              child: AppTip(
                word: _lower ? 'Upper' : 'Lower',
                demo: AppDemo.toggle,
                above: true,
                child: IconButton(
                  icon: Icon(_lower ? Icons.upload : Icons.download),
                  onPressed: () => setState(() => _lower = !_lower),
                ),
              ),
            ),
          MergeSemantics(
            child: AppTip(
              word: 'Names',
              demo: _names ? AppDemo.hide : AppDemo.show,
              above: true,
              child: IconButton(
                icon: Icon(_names ? Icons.label : Icons.label_off),
                onPressed: () => setState(() => _names = !_names),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _feed() {
    final names = widget.replay.names;
    final me = widget.replay.player;
    return SizedBox(
      height: 48,
      child: ListView(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: AppSpacing.sm),
        children: [
          for (final k in _r.kills)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: AppSpacing.xs),
              child: ActionChip(
                onPressed: () => _seek(k.t - 3),
                label: Text(
                  '${clock(k.t)} ${names[k.killer] ?? 'world'} '
                  '› ${names[k.victim] ?? k.victim} · ${k.weapon}'
                  '${k.hs ? ' · HS' : ''}',
                ),
                // his death red, his kill green, as on the scrubber
                avatar: k.victim != me && k.killer != me
                    ? null
                    : CircleAvatar(
                        radius: 5,
                        backgroundColor: k.victim == me
                            ? context.statusColors.danger
                            : context.statusColors.success,
                      ),
              ),
            ),
        ],
      ),
    );
  }
}

/// The round's events as ticks along the scrubber: his kills green, his
/// death red, other kills grey, grenades small, the bomb red.
class TimelinePainter extends CustomPainter {
  /// Ticks of [round] of [replay].
  const new(this.replay, this.round, this.theme);

  /// The colours of the marks.
  final ThemeData theme;

  /// The match.
  final Replay replay;

  /// The round.
  final ReplayRound round;

  @override
  void paint(Canvas canvas, Size size) {
    if (round.length <= 0) return;
    // The slider's track is inset by its thumb's room on both ends.
    const inset = 24.0;
    final w = size.width - 2 * inset;
    double x(double t) => inset + w * (t / round.length).clamp(0, 1);
    void tick(double t, Color color, double h) => canvas.drawLine(
      Offset(x(t), size.height / 2 - h),
      Offset(x(t), size.height / 2 - 4),
      Paint()
        ..strokeWidth = 2
        ..color = color,
    );
    final status =
        theme.extension<AppStatusColors>() ?? const AppStatusColors.standard();
    for (final n in round.nades) {
      tick(n.t, theme.colorScheme.onSurfaceVariant, 8);
    }
    for (final b in round.bomb) {
      tick(b.t, status.danger, 14);
    }
    for (final k in round.kills) {
      tick(
        k.t,
        k.victim == replay.player
            ? status.danger
            : k.killer == replay.player
            ? status.success
            : theme.colorScheme.onSurface,
        12,
      );
    }
  }

  @override
  bool shouldRepaint(TimelinePainter old) => old.round != round;
}
