/// A flagged round's first-person clip: 6 s before his death to 2 s after,
/// with play/pause, a scrubber and a speed chip.
library;

import 'dart:async';

import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/map/replay_view.dart';
import 'package:cs2_coach/services/app_player.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The speeds the chip cycles through, slowest first; the clip starts at the
/// last (normal) one.
const clipRates = [0.25, 0.5, 1.0];

/// What the round shows until its clip has been recorded.
const clipPending =
    'Your view of this round gets recorded in the background soon';

/// The button that records the round's view now.
const clipRecordNow = 'Record now';

/// The clip's length in seconds until the player knows it (6 s + 2 s).
const clipSeconds = 8.0;

/// The speed chip's text: 0.25×, 0.5×, 1×.
String rateLabel(double rate) =>
    '${rate == rate.roundToDouble() ? rate.round() : rate}×';

/// Plays the round's clip at [uri], paused at 1×, or says it is not there yet.
class RoundClip extends StatefulWidget {
  /// A clip of [uri] (null: not recorded yet), fetched with [headers], played
  /// by a [player] made once the clip exists.
  const new({
    required this.player,
    required this.uri,
    required this.headers,
    this.status,
    this.progress,
    this.onRecord,
    this.onChanged,
    super.key,
  });

  /// Why the clip is not there yet and when it was tried last (the coach's
  /// `clip_status`), shown instead of [clipPending] when there is one.
  final String? status;

  /// How far the coach is with recording it while it records, else null. It is
  /// the coach's own record, so it survives leaving the round and coming back.
  final ClipProgress? progress;

  /// Asks for a fresh state from the coach (after a click, so the progress
  /// shows at once).
  final Future<void> Function()? onChanged;

  /// Records the clip now; throws with the reason when it cannot. Null: no
  /// button.
  final Future<void> Function()? onRecord;

  /// Makes the player (owned and disposed by this widget).
  final AppPlayerFactory player;

  /// The clip, or null while it is not recorded.
  final Uri? uri;

  /// The token header.
  final Map<String, String> headers;

  @override
  State<RoundClip> createState() => _RoundClipState();
}

class _RoundClipState extends State<RoundClip> {
  String? _asked;
  bool _asking = false;
  double _pos = 0;
  double _len = clipSeconds;
  bool _playing = false;
  double _rate = 1;
  AppPlayer? _player;
  final _subs = <StreamSubscription<Object>>[];

  @override
  void initState() {
    super.initState();
    _open();
  }

  @override
  void didUpdateWidget(RoundClip old) {
    super.didUpdateWidget(old);
    if (old.uri != widget.uri) _open();
  }

  @override
  void dispose() {
    for (final s in _subs) {
      unawaited(s.cancel());
    }
    unawaited(_player?.dispose());
    super.dispose();
  }

  /// Opens the clip, paused at 1x (the player is made on the first clip).
  void _open() {
    final uri = widget.uri;
    if (uri == null) {
      unawaited(_player?.pause());
      return;
    }
    final p = _player ??= widget.player();
    if (_subs.isEmpty) {
      _subs.addAll([
        p.position.listen((d) => setState(() => _pos = d.inMilliseconds / 1e3)),
        p.duration.listen((d) {
          if (d > Duration.zero) setState(() => _len = d.inMilliseconds / 1e3);
        }),
        p.playing.listen((v) => setState(() => _playing = v)),
      ]);
    }
    _rate = 1;
    unawaited(_start(p, uri));
  }

  Future<void> _start(AppPlayer p, Uri uri) async {
    await p.open(uri, widget.headers);
    await p.setRate(1);
    await p.pause();
  }

  Future<void> _record() async {
    if (_asking) return;
    setState(() {
      _asking = true;
      _asked = 'Asking the coach to record...';
    });
    try {
      await widget.onRecord!();
      await widget.onChanged?.call();
      if (mounted) setState(() => _asked = null);
    } on Object catch (e) {
      if (mounted) setState(() => _asked = '$e');
    } finally {
      if (mounted) setState(() => _asking = false);
    }
  }

  void _cycle() {
    final next = clipRates[(clipRates.indexOf(_rate) + 1) % clipRates.length];
    setState(() => _rate = next);
    unawaited(_player!.setRate(next));
  }

  @override
  Widget build(BuildContext context) {
    final p = _player;
    if (widget.uri == null || p == null) {
      final progress = widget.progress;
      return Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: Column(
          children: [
            if (progress != null) ...[
              const Text(
                'Recording this round now',
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: AppSpacing.xs),
              LinearProgressIndicator(
                key: const ValueKey('clip-progress'),
                value: progress.fraction,
              ),
              const SizedBox(height: AppSpacing.xs),
              Text(
                'Step ${progress.done} of ${progress.total}: ${progress.label}',
                key: const ValueKey('clip-stage'),
                textAlign: TextAlign.center,
              ),
            ] else
              Text(widget.status ?? clipPending, textAlign: TextAlign.center),
            if (_asked != null) Text(_asked!, textAlign: TextAlign.center),
            if (widget.onRecord != null)
              TextButton(
                key: const ValueKey('clip-record-now'),
                // grey while it asks and for as long as the coach records
                onPressed: _asking || progress != null ? null : _record,
                child: const Text(clipRecordNow),
              ),
          ],
        ),
      );
    }
    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        AspectRatio(
          aspectRatio: 16 / 9,
          child: ColoredBox(color: Colors.black, child: p.buildSurface()),
        ),
        Row(
          children: [
            IconButton(
              tooltip: _playing ? 'Pause' : 'Play',
              icon: Icon(_playing ? Icons.pause : Icons.play_arrow),
              onPressed: _playing ? p.pause : p.play,
            ),
            Expanded(
              child: Slider(
                value: _pos.clamp(0, _len),
                max: _len,
                onChanged: (v) => unawaited(
                  p.seek(Duration(milliseconds: (v * 1e3).round())),
                ),
              ),
            ),
            Text('${clock(_pos)} / ${clock(_len)}'),
            const SizedBox(width: AppSpacing.xs),
            ActionChip(
              key: const ValueKey('clip-rate'),
              label: Text(rateLabel(_rate)),
              onPressed: _cycle,
            ),
            const SizedBox(width: AppSpacing.xs),
          ],
        ),
      ],
    );
  }
}
