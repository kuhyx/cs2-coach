/// The phone's own copy of everything the coach sent (kuhy, 2026-12-21: "make
/// cs2 coach app offline first, whenever it fetches data it should hold it").
///
/// Plain files under one folder: the state, the map data, the change texts,
/// the videos and the actions still to send. Each write goes to a temporary
/// file and is renamed, so a crash or a dead battery never leaves half a
/// file where a whole one was.
library;

import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:path_provider/path_provider.dart';

/// A folder of files the app keeps.
class OfflineDisk {
  /// The files under [root] (made when first written to).
  const new(this.root);

  /// The app's own folder, which Android keeps until the app is removed.
  static Future<OfflineDisk> open() async => OfflineDisk(
    Directory('${(await getApplicationSupportDirectory()).path}/offline'),
  );

  /// Where the files are.
  final Directory root;

  /// The file called [name] (`videos/ab.mp4`); its folder exists.
  File file(String name) {
    final f = File('${root.path}/$name');
    f.parent.createSync(recursive: true);
    return f;
  }

  /// Whether [name] is kept.
  bool has(String name) => File('${root.path}/$name').existsSync();

  /// [name]'s text, null when it is not kept.
  String? readText(String name) =>
      has(name) ? utf8.decode(file(name).readAsBytesSync()) : null;

  /// [name]'s bytes, null when it is not kept.
  Uint8List? readBytes(String name) =>
      has(name) ? file(name).readAsBytesSync() : null;

  /// Keeps [text] as [name].
  void writeText(String name, String text) =>
      writeBytes(name, Uint8List.fromList(utf8.encode(text)));

  /// Keeps [bytes] as [name], whole or not at all.
  void writeBytes(String name, Uint8List bytes) {
    final f = file(name);
    File('${f.path}.tmp')
      ..writeAsBytesSync(bytes, flush: true)
      ..renameSync(f.path);
  }

  /// Forgets [name].
  void remove(String name) {
    if (has(name)) file(name).deleteSync();
  }

  /// Makes the finished download [part] the file [name].
  void adopt(File part, String name) => part.renameSync(file(name).path);

  /// The unfinished download of [name].
  File partOf(String name) => File('${file(name).path}.part');

  /// How many bytes everything kept takes.
  int get bytes => !root.existsSync()
      ? 0
      : root
            .listSync(recursive: true)
            .whereType<File>()
            .fold(0, (n, f) => n + f.lengthSync());

  /// How many files of [folder] are kept (the finished ones).
  int count(String folder) {
    final dir = Directory('${root.path}/$folder');
    if (!dir.existsSync()) return 0;
    return dir
        .listSync()
        .whereType<File>()
        .where((f) => !f.path.endsWith('.part') && !f.path.endsWith('.tmp'))
        .length;
  }
}
