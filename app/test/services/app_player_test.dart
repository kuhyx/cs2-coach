import 'package:cs2_coach/services/app_player.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:media_kit/media_kit.dart';
import 'package:media_kit_video/media_kit_video.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  MediaKit.ensureInitialized();

  test('opens with the token header and drives playback', () async {
    final player = MediaKitPlayer(attachVideo: false);
    await player.open(Uri.parse('http://127.0.0.1:1/v.mkv'), const {
      'X-CS2C-App': 't',
    });
    expect(player.position, isA<Stream<Duration>>());
    expect(player.duration, isA<Stream<Duration>>());
    expect(player.playing, isA<Stream<bool>>());
    await player.play();
    await player.seek(const Duration(seconds: 3));
    await player.setRate(0.5);
    await player.pause();
    await player.dispose();
  });

  test('builds a video surface', () {
    expect(MediaKitPlayer().buildSurface(), isA<Video>());
  });
}
