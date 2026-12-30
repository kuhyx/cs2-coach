/// The browser version's one extra sheet: the visitor's data in and out.
library;

import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/site/files.dart';
import 'package:cs2_coach/site/site_coach.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The page's coach, set before the app starts.
late SiteCoach siteData;

/// The file picker and download (a test has no browser and sets its own).
Future<PickedFile?> Function() picker = pickFile;

/// See [picker].
void Function(String name, String text) saver = downloadText;

/// Reads a file the visitor picks as a match report.
Future<void> importMatch(BuildContext context, CoachStore store) async {
  final file = await picker();
  if (file == null || !context.mounted) return;
  try {
    siteData.addMatch(file.name, file.text, file.modified);
  } on FormatException catch (e) {
    showError(context, e.message);
    return;
  }
  await store.refresh();
  if (context.mounted) showToast(context, 'Added');
}

/// Import, backup, restore, start empty, sample.
Future<void> showSiteData(BuildContext context, CoachStore store) async {
  Future<void> then(BuildContext context, void Function() change) async {
    Navigator.pop(context);
    change();
    await store.refresh();
  }

  await showDialog<void>(
    context: context,
    builder: (dialog) => AlertDialog(
      title: const Text('Data'),
      // The rows bring their own side padding.
      contentPadding: const EdgeInsets.symmetric(vertical: AppSpacing.md),
      scrollable: true,
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Padding(
            padding: EdgeInsets.symmetric(horizontal: AppSpacing.lg),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Empty(Icons.lock_outline, 'Local'),
                SelectableText('python -m coach.analyze DEMO > match.json'),
              ],
            ),
          ),
          ListTile(
            leading: const Icon(Icons.upload_file),
            title: const Text('Import'),
            onTap: () async {
              Navigator.pop(dialog);
              await importMatch(context, store);
            },
          ),
          ListTile(
            leading: const Icon(Icons.download),
            title: const Text('Backup'),
            onTap: () {
              saver('cs2-coach-backup.json', siteData.export());
              Navigator.pop(dialog);
            },
          ),
          ListTile(
            leading: const Icon(Icons.restore),
            title: const Text('Restore'),
            onTap: () async {
              Navigator.pop(dialog);
              final file = await picker();
              if (file == null || !context.mounted) return;
              try {
                siteData.restore(file.text);
              } on FormatException catch (e) {
                showError(context, e.message);
                return;
              }
              await store.refresh();
            },
          ),
          ListTile(
            leading: const Icon(Icons.delete_outline),
            title: const Text('Erase'),
            onTap: () async {
              final yes = await confirmDestructive(
                dialog,
                title: 'Erase?',
                message: 'Everything',
                confirmLabel: 'Erase',
              );
              if (yes && dialog.mounted) await then(dialog, siteData.clear);
            },
          ),
          ListTile(
            leading: const Icon(Icons.science_outlined),
            title: const Text('Sample'),
            onTap: () async {
              final yes = await confirmDestructive(
                dialog,
                title: 'Sample?',
                message: 'Overwrite',
                confirmLabel: 'Load',
              );
              if (yes && dialog.mounted) await then(dialog, siteData.reset);
            },
          ),
        ],
      ),
    ),
  );
}
