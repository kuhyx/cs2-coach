/// The coach's address and app token as kuhy typed them on the phone, kept
/// across restarts (the public APK carries no token).
library;

import 'package:cs2_coach/data/coach_api.dart';
import 'package:shared_preferences/shared_preferences.dart';

const _hostKey = 'coach_host';
const _tokenKey = 'coach_token';

/// The saved connection, else [fallback] (the build's defaults).
Future<CoachConfig> loadConfig(CoachConfig fallback) async {
  final prefs = await SharedPreferences.getInstance();
  final token = prefs.getString(_tokenKey) ?? '';
  if (token.isEmpty) return fallback;
  return CoachConfig(
    baseUrl: prefs.getString(_hostKey) ?? fallback.baseUrl,
    token: token,
  );
}

/// Keeps [config] for the next start.
Future<void> saveConfig(CoachConfig config) async {
  final prefs = await SharedPreferences.getInstance();
  await prefs.setString(_hostKey, config.baseUrl);
  await prefs.setString(_tokenKey, config.token);
}

/// [address] as a base URL: `10.8.0.1` -> `http://10.8.0.1:8765`; null when
/// it is empty.
String? baseUrlOf(String address) {
  var a = address.trim();
  while (a.endsWith('/')) {
    a = a.substring(0, a.length - 1);
  }
  if (a.isEmpty) return null;
  if (!a.contains('://')) a = 'http://$a';
  final uri = Uri.tryParse(a);
  if (uri == null || uri.host.isEmpty) return null;
  return uri.hasPort ? a : '$a:8765';
}
