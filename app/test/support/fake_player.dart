import 'dart:async';

import 'package:cs2_coach/services/app_player.dart';
import 'package:material_ui/material_ui.dart';

/// A plain-Dart [AppPlayer]: records calls, emits what the test pushes.
class FakePlayer implements AppPlayer {
  final positions = StreamController<Duration>.broadcast(sync: true);
  final durations = StreamController<Duration>.broadcast(sync: true);
  final playings = StreamController<bool>.broadcast(sync: true);
  final calls = <String>[];
  Uri? opened;
  Map<String, String>? headers;

  @override
  Future<void> open(Uri uri, Map<String, String> headers) async {
    opened = uri;
    this.headers = headers;
  }

  @override
  Stream<Duration> get position => positions.stream;

  @override
  Stream<Duration> get duration => durations.stream;

  @override
  Stream<bool> get playing => playings.stream;

  @override
  Future<void> play() async => calls.add('play');

  @override
  Future<void> pause() async => calls.add('pause');

  @override
  Future<void> seek(Duration to) async => calls.add('seek ${to.inSeconds}');

  @override
  Future<void> setRate(double rate) async => calls.add('rate $rate');

  @override
  Widget buildSurface() => const SizedBox(key: ValueKey('surface'));

  @override
  Future<void> dispose() async => calls.add('dispose');
}
