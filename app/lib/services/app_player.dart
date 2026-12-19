/// The video-playback seam (as in dufs-cloud).
///
/// [AppPlayer] is all the review screen touches, so its tests drive a plain
/// Dart fake; [MediaKitPlayer] is the thin libmpv implementation.
library;

import 'package:material_ui/material_ui.dart';
import 'package:media_kit/media_kit.dart';
import 'package:media_kit_video/media_kit_video.dart';

/// Builds the player of a review screen; injectable for tests.
typedef AppPlayerFactory = AppPlayer Function();

/// A video player that streams HTTP with the coach's token header.
abstract class AppPlayer {
  /// Starts playing [uri], sending [headers].
  Future<void> open(Uri uri, Map<String, String> headers);

  /// Playback position, as it advances.
  Stream<Duration> get position;

  /// Total duration, once known.
  Stream<Duration> get duration;

  /// Whether it plays.
  Stream<bool> get playing;

  /// Resumes.
  Future<void> play();

  /// Pauses.
  Future<void> pause();

  /// Jumps to [to].
  Future<void> seek(Duration to);

  /// Sets the playback speed (1 is normal).
  Future<void> setRate(double rate);

  /// The video surface.
  Widget buildSurface();

  /// Releases the native player.
  Future<void> dispose();
}

/// [AppPlayer] backed by media_kit (libmpv).
class MediaKitPlayer implements AppPlayer {
  /// A player with a video output, unless [attachVideo] is false (tests: an
  /// attached output blocks on a texture channel a test host lacks).
  new({bool attachVideo = true}) {
    if (attachVideo) _controller = VideoController(_player);
  }

  final Player _player = Player();
  late final VideoController _controller;

  @override
  Future<void> open(Uri uri, Map<String, String> headers) =>
      _player.open(Media('$uri', httpHeaders: headers));

  @override
  Stream<Duration> get position => _player.stream.position;

  @override
  Stream<Duration> get duration => _player.stream.duration;

  @override
  Stream<bool> get playing => _player.stream.playing;

  @override
  Future<void> play() => _player.play();

  @override
  Future<void> pause() => _player.pause();

  @override
  Future<void> seek(Duration to) => _player.seek(to);

  @override
  Future<void> setRate(double rate) => _player.setRate(rate);

  @override
  Widget buildSurface() => Video(controller: _controller, controls: null);

  @override
  Future<void> dispose() => _player.dispose();
}
