/// "Connect Steam for match demos": the coach logs in to Steam once (account
/// and password, then the code Steam mails) and keeps only the refresh
/// token; the password is never stored (coach/steamlogin.py, web steam.ts).
library;

import 'dart:async';

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The button's words.
const steamLabel = 'Connect Steam for match demos';

/// Steam's error names in words.
String steamWhy(String error) {
  if (RegExp('InvalidPassword', caseSensitive: false).hasMatch(error)) {
    return 'wrong account name or password';
  }
  if (RegExp('RateLimit', caseSensitive: false).hasMatch(error)) {
    return 'too many tries: Steam wants a pause, try again in a while';
  }
  if (RegExp('InvalidLoginAuthCode|TwoFactorCodeMismatch').hasMatch(error)) {
    return 'wrong code';
  }
  return error.isEmpty ? '?' : error;
}

/// Opens the login dialog over [store]; [poll] is the health poll interval.
Future<void> connectSteam(
  BuildContext context,
  CoachStore store, {
  Duration poll = const Duration(seconds: 2),
}) => showDialog<void>(
  context: context,
  builder: (_) => SteamDialog(store, poll: poll),
);

/// The login dialog: the form, then Steam's steps as the coach reports them.
class SteamDialog extends StatefulWidget {
  /// A login through [store], following it every [poll].
  const new(this.store, {required this.poll, super.key});

  /// The coach.
  final CoachStore store;

  /// How often the coach's login step is asked.
  final Duration poll;

  @override
  State<SteamDialog> createState() => _SteamDialogState();
}

class _SteamDialogState extends State<SteamDialog> {
  final _account = TextEditingController();
  final _password = TextEditingController();
  final _code = TextEditingController();
  Map<String, dynamic>? _login;
  String _token = '';
  String? _note;
  Timer? _timer;

  @override
  void dispose() {
    _timer?.cancel();
    _account.dispose();
    _password.dispose();
    _code.dispose();
    super.dispose();
  }

  Future<void> _post(String action, Map<String, Object?> body) async {
    try {
      await widget.store.api.post(action, body);
    } on CoachApiException {
      setState(() => _note = 'The coach did not answer: start again.');
      return;
    }
    await _follow();
  }

  Future<void> _start() async {
    final body = {'account': _account.text.trim(), 'password': _password.text};
    _password.clear();
    setState(() => _login = {'state': 'starting'});
    await _post('steam_login', body);
  }

  Future<void> _follow() async {
    _timer?.cancel();
    try {
      final steam = obj((await widget.store.health())['steam']);
      if (!mounted) return;
      setState(() {
        _note = null;
        _login = obj(steam['login']);
        _token = str(steam['token']);
      });
    } on CoachApiException {
      // The coach is busy logging in; ask again.
    }
    final state = str(_login?['state']);
    if (!mounted || state == 'ok' || state == 'error') {
      unawaited(widget.store.refresh());
      return;
    }
    _timer = Timer(widget.poll, _follow);
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text(steamLabel),
    content: SizedBox(
      width: 360,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [..._body(), if (_note case final n?) _say(n, danger: true)],
      ),
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('Close'),
      ),
    ],
  );

  static Widget _say(String text, {bool danger = false}) => Padding(
    padding: const EdgeInsets.symmetric(vertical: AppSpacing.xs),
    child: Text(
      text,
      style: danger ? const TextStyle(color: AppPalette.danger) : null,
    ),
  );

  List<Widget> _body() {
    final l = _login;
    if (l == null) {
      return [
        TextField(
          key: const ValueKey('steam-account'),
          controller: _account,
          autofocus: true,
          decoration: const InputDecoration(labelText: 'Steam account name'),
        ),
        TextField(
          key: const ValueKey('steam-password'),
          controller: _password,
          obscureText: true,
          decoration: const InputDecoration(labelText: 'Password'),
          onSubmitted: (_) => _start(),
        ),
        const SizedBox(height: AppSpacing.sm),
        FilledButton(onPressed: _start, child: const Text('Log in')),
        _say('Used once to log in, never stored. Steam then mails a code.'),
      ];
    }
    final state = str(l['state']);
    if (state == 'ok' && _token == 'ok') {
      return [
        _say(
          'Connected. Match demos now download after each match, once CS2 '
          'is closed.',
        ),
      ];
    }
    if (state == 'error') {
      return [
        _say('Login failed: ${steamWhy(str(l['error']))}', danger: true),
        FilledButton(
          onPressed: () => setState(() => _login = null),
          child: const Text('Try again'),
        ),
      ];
    }
    if (state == 'code') {
      final email = l['email'];
      return [
        if (l['retry'] == true)
          _say('Wrong code. Type the newest one again:', danger: true),
        _say(
          email is String
              ? 'Steam mailed a code to your $email address. Type it here:'
              : 'Type the Steam Guard code:',
        ),
        TextField(
          key: const ValueKey('steam-code'),
          controller: _code,
          autofocus: true,
          textCapitalization: TextCapitalization.characters,
          onSubmitted: (_) => _sendCode(),
        ),
        const SizedBox(height: AppSpacing.sm),
        FilledButton(onPressed: _sendCode, child: const Text('Log in')),
      ];
    }
    return [
      _say(switch (state) {
        'checking' => 'Checking the code…',
        'link' => 'Steam mailed you a link: open the mail and click it.',
        'approve' || 'scanned' => 'Tap Approve in the Steam app.',
        _ => 'Logging in to Steam…',
      }),
      const LinearProgressIndicator(),
    ];
  }

  Future<void> _sendCode() async {
    final code = _code.text.trim();
    _code.clear();
    setState(() => _login = {'state': 'checking'});
    await _post('steam_code', {'code': code});
  }
}
