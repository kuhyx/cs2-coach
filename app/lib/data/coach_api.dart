/// The coach's HTTP API on the PC (coach.gui and coach.gui_app).
///
/// On the phone it is reached over WireGuard or the LAN, on the desktop over
/// 127.0.0.1; every request carries the app token in `X-CS2C-App`.
library;

import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

/// Where the coach runs and the token it wants.
class CoachConfig {
  /// A config for [baseUrl] (no trailing slash) with [token].
  const new({required this.baseUrl, required this.token});

  /// The phone build's defaults: `--dart-define CS2C_HOST=...` and
  /// `CS2C_TOKEN=...`, set by the deploy.
  factory fromEnvironment({
    String Function(String path)? readFile,
    String? home,
    bool? desktop,
  }) {
    const host = String.fromEnvironment(
      'CS2C_HOST',
      defaultValue: 'https://cs2.kuhy.duckdns.org',
    );
    const token = String.fromEnvironment('CS2C_TOKEN');
    final onDesktop = desktop ?? Platform.isLinux;
    if (!onDesktop) return const CoachConfig(baseUrl: host, token: token);
    return CoachConfig(
      baseUrl: 'http://127.0.0.1:8765',
      token: _desktopToken(
        readFile ?? (path) => File(path).readAsStringSync(),
        home ?? Platform.environment['HOME'] ?? '',
      ),
    );
  }

  /// The coach's base URL, such as `http://10.8.0.1:8765`.
  final String baseUrl;

  /// The app token (data/app_token on the PC).
  final String token;

  static String _desktopToken(String Function(String) read, String home) {
    try {
      return read('$home/src/cs2-coach/data/app_token').trim();
    } on FileSystemException {
      return '';
    }
  }

  /// The request headers every call sends.
  Map<String, String> get headers => {'X-CS2C-App': token};

  /// The absolute URL of [path] (which starts with a slash).
  Uri url(String path) => Uri.parse('$baseUrl$path');
}

/// A failed call: the HTTP status (0 when the coach was not reachable).
class CoachApiException implements Exception {
  /// A failure with [status], the server's [message] (its error code, such
  /// as `busy` or `score`) and its [detail].
  const new(this.status, this.message, [this.detail]);

  /// The HTTP status, or 0 for a network error.
  final int status;

  /// What went wrong: the coach's error code or the response text.
  final String message;

  /// The coach's `detail` (finish's evidence when it wants a typed score).
  final Object? detail;

  @override
  String toString() => status == 0 ? message : 'HTTP $status: $message';
}

/// Typed access to the coach's endpoints.
class CoachApi {
  /// An API over [client] (injected so tests can fake the server).
  new(this.config, {http.Client? client}) : _client = client ?? http.Client();

  /// Where the coach is (changed when kuhy connects the app elsewhere).
  CoachConfig config;
  final http.Client _client;

  /// GETs [path] and decodes its JSON object.
  Future<Map<String, dynamic>> getJson(String path) async {
    final response = await _send(
      () => _client.get(config.url(path), headers: config.headers),
    );
    return _object(response);
  }

  /// GETs [path] as raw bytes (the radar images).
  Future<Uint8List> getBytes(String path) async {
    final response = await _send(
      () => _client.get(config.url(path), headers: config.headers),
    );
    return response.bodyBytes;
  }

  /// POSTs [body] to `/api/<action>` (start, finish, suggestion, ...).
  Future<void> post(String action, Map<String, Object?> body) async {
    await _send(
      () => _client.post(
        config.url('/api/$action'),
        headers: {...config.headers, 'Content-Type': 'application/json'},
        body: jsonEncode(body),
      ),
    );
  }

  /// The radar image URL of [map] (`de_nuke_lower` for a lower floor).
  Uri radarImage(String map) => config.url('/api/radar/$map.png');

  /// The session video URL of review [reviewId] (HTTP Range for seeking).
  Uri video(String reviewId) => config.url('/api/video/$reviewId');

  Future<http.Response> _send(Future<http.Response> Function() call) async {
    final http.Response response;
    try {
      response = await call();
    } on Exception catch (error) {
      throw CoachApiException(0, 'The coach is not reachable: $error');
    }
    if (response.statusCode != 200) {
      final (message, detail) = _error(response);
      throw CoachApiException(response.statusCode, message, detail);
    }
    return response;
  }

  static (String, Object?) _error(http.Response response) {
    try {
      final body = jsonDecode(response.body);
      if (body is Map && body['error'] != null) {
        return ('${body['error']}', body['detail']);
      }
    } on FormatException {
      return (response.body, null);
    }
    return (response.body, null);
  }

  static Map<String, dynamic> _object(http.Response response) {
    final body = jsonDecode(utf8.decode(response.bodyBytes));
    if (body is Map<String, dynamic>) return body;
    throw const CoachApiException(200, 'not a JSON object');
  }
}
