/// The coach's address and app token as kuhy typed them on the phone, kept
/// across restarts (the public APK carries no token).
library;

import 'package:cs2_coach/data/coach_api.dart';
import 'package:shared_preferences/shared_preferences.dart';

const _hostKey = 'coach_host';

/// The coach from any network, mobile data included, no VPN: Caddy on the
/// PC (kuhy.duckdns.org) in front of the coach's app API, which wants the
/// app token. kuhy, 2026-12-17: "the phone should be able to reach it from
/// any network, mobile included, without any VPN".
const publicUrl = 'https://cs2.kuhy.duckdns.org';

/// The addresses of app-v0.1.0 that only work on WireGuard or the home LAN:
/// a saved one of these becomes [publicUrl].
const _privateUrls = {'http://10.8.0.1:8765', 'http://192.168.1.43:8765'};
const _tokenKey = 'coach_token';

/// The saved connection, else [fallback] (the build's defaults).
Future<CoachConfig> loadConfig(CoachConfig fallback) async {
  final prefs = await SharedPreferences.getInstance();
  final token = prefs.getString(_tokenKey) ?? '';
  if (token.isEmpty) return fallback;
  return CoachConfig(
    baseUrl: switch (prefs.getString(_hostKey)) {
      final h? when !_privateUrls.contains(h) => h,
      _ => fallback.baseUrl,
    },
    token: token,
  );
}

/// Keeps [config] for the next start.
Future<void> saveConfig(CoachConfig config) async {
  final prefs = await SharedPreferences.getInstance();
  await prefs.setString(_hostKey, config.baseUrl);
  await prefs.setString(_tokenKey, config.token);
}

/// [address] as a base URL: a bare `10.8.0.1` -> `http://10.8.0.1:8765`, one
/// with a scheme as typed (`https://cs2.kuhy.duckdns.org`); null when empty.
String? baseUrlOf(String address) {
  var a = address.trim();
  while (a.endsWith('/')) {
    a = a.substring(0, a.length - 1);
  }
  if (a.isEmpty) return null;
  final bare = !a.contains('://');
  if (bare) a = 'http://$a';
  final uri = Uri.tryParse(a);
  if (uri == null || uri.host.isEmpty) return null;
  return bare && !uri.hasPort ? '$a:8765' : a;
}
