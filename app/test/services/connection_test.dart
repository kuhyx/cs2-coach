import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/services/connection.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  const build = CoachConfig(baseUrl: 'http://10.8.0.1:8765', token: '');

  test('nothing saved: the build defaults', () async {
    SharedPreferences.setMockInitialValues({});
    final c = await loadConfig(build);
    expect([c.baseUrl, c.token], ['http://10.8.0.1:8765', '']);
  });

  test('a saved connection wins and survives', () async {
    SharedPreferences.setMockInitialValues({});
    await saveConfig(
      const CoachConfig(baseUrl: 'http://192.168.1.5:8765', token: 'abc'),
    );
    final c = await loadConfig(build);
    expect([c.baseUrl, c.token], ['http://192.168.1.5:8765', 'abc']);
  });

  test('a saved token without an address keeps the build address', () async {
    SharedPreferences.setMockInitialValues({'coach_token': 'abc'});
    final c = await loadConfig(build);
    expect([c.baseUrl, c.token], ['http://10.8.0.1:8765', 'abc']);
  });

  test(
    "app-v0.1.0's WireGuard or LAN address moves to the public one",
    () async {
      for (final old in ['http://10.8.0.1:8765', 'http://192.168.1.43:8765']) {
        SharedPreferences.setMockInitialValues({
          'coach_host': old,
          'coach_token': 'abc',
        });
        final c = await loadConfig(
          const CoachConfig(baseUrl: publicUrl, token: ''),
        );
        expect([c.baseUrl, c.token], [publicUrl, 'abc']);
      }
    },
  );

  test('addresses as typed', () {
    expect(baseUrlOf('10.8.0.1'), 'http://10.8.0.1:8765');
    expect(baseUrlOf(' http://pc:9000/ '), 'http://pc:9000');
    expect(baseUrlOf('https://cs2.kuhy.duckdns.org'), publicUrl);
    expect(baseUrlOf('pc'), 'http://pc:8765');
    expect(baseUrlOf('  '), isNull);
    expect(baseUrlOf('http:///x'), isNull);
    expect(baseUrlOf('http://[::1'), isNull);
  });
}
