/// Where the app finds the coach: its address and the app token from the PC
/// (data/app_token), typed once on the phone and kept.
library;

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/services/connection.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// Opens the connection dialog over [store].
Future<void> connectCoach(BuildContext context, CoachStore store) =>
    showDialog<void>(context: context, builder: (_) => ConnectDialog(store));

/// The address and token form; it closes once the coach answers.
class ConnectDialog extends StatefulWidget {
  /// The form for [store].
  const new(this.store, {super.key});

  /// The coach.
  final CoachStore store;

  @override
  State<ConnectDialog> createState() => _ConnectDialogState();
}

class _ConnectDialogState extends State<ConnectDialog> {
  late final _address = TextEditingController(
    text: widget.store.api.config.baseUrl,
  );
  final _token = TextEditingController();
  String? _note;
  bool _busy = false;

  @override
  void dispose() {
    _address.dispose();
    _token.dispose();
    super.dispose();
  }

  Future<void> _connect() async {
    final base = baseUrlOf(_address.text);
    final token = _token.text.trim();
    if (base == null || token.isEmpty) {
      setState(() => _note = 'Type the address and the token.');
      return;
    }
    setState(() => _busy = true);
    final store = widget.store;
    await store.connect(CoachConfig(baseUrl: base, token: token));
    if (!mounted) return;
    if (store.error == null) {
      Navigator.pop(context);
      return;
    }
    setState(() {
      _busy = false;
      _note = store.errorStatus == 403
          ? 'The coach refused the token: copy it again.'
          : 'No answer: ${store.error}';
    });
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Connect to the coach'),
    content: SizedBox(
      width: 360,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          TextField(
            key: const ValueKey('coach-address'),
            controller: _address,
            keyboardType: TextInputType.url,
            decoration: const InputDecoration(
              labelText: 'Address',
              helperText: 'WireGuard 10.8.0.1, or the PC on the home LAN',
            ),
          ),
          TextField(
            key: const ValueKey('coach-token'),
            controller: _token,
            obscureText: true,
            decoration: const InputDecoration(
              labelText: 'App token',
              helperText: 'On the PC: ~/src/cs2-coach/data/app_token',
            ),
            onSubmitted: (_) => _connect(),
          ),
          if (_note case final n?)
            Padding(
              padding: const EdgeInsets.only(top: AppSpacing.sm),
              child: Text(n, style: const TextStyle(color: AppPalette.danger)),
            ),
        ],
      ),
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('Cancel'),
      ),
      FilledButton(
        onPressed: _busy ? null : _connect,
        child: const Text('Connect'),
      ),
    ],
  );
}
