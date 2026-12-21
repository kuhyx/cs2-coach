/// What the phone holds for the times the coach is out of reach: the banner
/// text and the "Offline copy" dialog (kuhy, 2026-12-21: "make cs2 coach app
/// offline first").
library;

import 'package:cs2_coach/offline/sync.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:material_ui/material_ui.dart';

/// The banner when the coach is out of reach: why, which copy is shown, and
/// how much of his work waits to be sent.
String offlineText(CoachStore store) {
  final at = store.lastSync;
  final waiting = store.pending;
  return [
    store.errorStatus == 0
        ? 'Offline: the coach is not reachable.'
        : 'Offline: ${store.error}',
    if (at != null) 'Showing the copy from ${_when(at)}.',
    if (waiting > 0) '$waiting waiting to send when the coach is back.',
  ].join(' ');
}

String _when(DateTime t) {
  String two(int n) => '$n'.padLeft(2, '0');
  return '${t.year}-${two(t.month)}-${two(t.day)} ${two(t.hour)}:${two(t.minute)}';
}

/// Opens the dialog of [sync]'s copy on the phone.
Future<void> showOfflineCopy(
  BuildContext context,
  CoachStore store,
  OfflineSync sync,
) => showDialog<void>(
  context: context,
  builder: (context) => OfflineDialog(store, sync),
);

/// What is on the phone, a switch for mobile data and a button to sync now.
class OfflineDialog extends StatelessWidget {
  /// The dialog over [store]'s copy, fetched by [sync].
  const new(this.store, this.sync, {super.key});

  /// The coach and its state.
  final CoachStore store;

  /// The fetcher.
  final OfflineSync sync;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: Listenable.merge([store, sync]),
    builder: (context, _) {
      final d = sync.disk;
      final at = store.lastSync;
      return AlertDialog(
        title: const Text('Offline copy'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              dense: true,
              title: const Text('Last sync with the coach'),
              trailing: Text(at == null ? 'never' : _when(at)),
            ),
            ListTile(
              dense: true,
              title: const Text('Session videos on the phone'),
              trailing: Text(
                '${d.count('videos')} of '
                '${store.state?.reviews.where((r) => r.hasVideo).length ?? 0}',
              ),
            ),
            ListTile(
              dense: true,
              title: const Text('Round clips on the phone'),
              trailing: Text('${d.count('clips')}'),
            ),
            ListTile(
              dense: true,
              title: const Text('Space used'),
              trailing: Text('${(d.bytes / 1e6).toStringAsFixed(0)} MB'),
            ),
            ListTile(
              dense: true,
              title: const Text('Waiting to send'),
              trailing: Text('${store.pending}'),
            ),
            SwitchListTile(
              key: const ValueKey('offline-mobile'),
              dense: true,
              title: const Text('Videos on mobile data'),
              value: sync.mobileVideos,
              onChanged: (on) => sync.mobileVideos = on,
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Close'),
          ),
          FilledButton(
            key: const ValueKey('offline-sync'),
            onPressed: sync.running ? null : store.refresh,
            child: Text(sync.running ? 'Syncing...' : 'Sync now'),
          ),
        ],
      );
    },
  );
}
