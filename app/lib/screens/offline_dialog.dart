/// What the phone holds for the times the coach is out of reach: the banner
/// text and the "Offline copy" dialog (kuhy, 2026-12-21: "make cs2 coach app
/// offline first").
library;

import 'package:cs2_coach/offline/sync.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The banner when the coach is out of reach: why, when the shown copy is from,
/// and how much of his work waits to be sent.
String offlineText(CoachStore store) {
  final at = store.lastSync;
  final waiting = store.pending;
  return [
    if (store.errorStatus == 0) 'Offline' else 'Offline: ${store.error}',
    if (at != null) _when(at),
    if (waiting > 0) '↑ $waiting',
  ].join(' · ');
}

String _when(DateTime t) {
  String two(int n) => '$n'.padLeft(2, '0');
  return '${t.year}-${two(t.month)}-${two(t.day)} '
      '${two(t.hour)}:${two(t.minute)}';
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
        title: const Text('Offline'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              leading: const Icon(Icons.sync),
              title: const Text('Synced'),
              trailing: Text(at == null ? 'Never' : _when(at)),
            ),
            ListTile(
              leading: const Icon(Icons.videocam),
              title: const Text('Videos'),
              trailing: Text(
                '${d.count('videos')}/'
                '${store.state?.reviews.where((r) => r.hasVideo).length ?? 0}',
              ),
            ),
            ListTile(
              leading: const Icon(Icons.movie),
              title: const Text('Clips'),
              trailing: Text('${d.count('clips')}'),
            ),
            ListTile(
              leading: const Icon(Icons.sd_storage),
              title: const Text('Space'),
              trailing: Text('${(d.bytes / 1e6).toStringAsFixed(0)} MB'),
            ),
            ListTile(
              leading: const Icon(Icons.upload),
              title: const Text('Queued'),
              trailing: Text('${store.pending}'),
            ),
            CheckboxListTile(
              key: const ValueKey('offline-mobile'),
              secondary: const Icon(Icons.signal_cellular_alt),
              title: const MergeSemantics(
                child: AppTip(
                  word: 'Download',
                  demo: AppDemo.download,
                  child: Text('Mobile'),
                ),
              ),
              value: sync.mobileVideos,
              onChanged: (on) => sync.mobileVideos = on!,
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
            child: Text(sync.running ? 'Syncing…' : 'Sync'),
          ),
        ],
      );
    },
  );
}
