import 'dart:io';
import 'dart:typed_data';

import 'package:cs2_coach/offline/disk.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/offline_kit.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('keeps text and bytes whole, and forgets them', () {
    final disk = tempDisk();
    expect(disk.bytes, 0);
    expect(disk.count('videos'), 0);
    expect(disk.readText('a/b.json'), isNull);
    expect(disk.readBytes('a/b.png'), isNull);
    disk
      ..writeText('a/b.json', '{"é": 1}')
      ..writeBytes('a/b.png', Uint8List.fromList([1, 2, 3]));
    expect(disk.readText('a/b.json'), '{"é": 1}');
    expect(disk.readBytes('a/b.png'), [1, 2, 3]);
    expect(File('${disk.root.path}/a/b.json.tmp').existsSync(), isFalse);
    expect(disk.has('a/b.png'), isTrue);
    disk
      ..remove('a/b.png')
      ..remove('a/b.png');
    expect(disk.has('a/b.png'), isFalse);
    expect(disk.bytes, 9);
  });

  test('a download is the file only once it is adopted', () {
    final disk = tempDisk();
    final part = disk.partOf('videos/1.mp4')..writeAsBytesSync([1, 2]);
    disk.writeText('videos/2.mp4', 'x');
    expect(disk.count('videos'), 1);
    disk.adopt(part, 'videos/1.mp4');
    expect(disk.count('videos'), 2);
    expect(disk.readBytes('videos/1.mp4'), [1, 2]);
  });

  test('opens in the app folder', () async {
    final dir = Directory.systemTemp.createTempSync('cs2c-support');
    addTearDown(() => dir.deleteSync(recursive: true));
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
          const MethodChannel('plugins.flutter.io/path_provider'),
          (call) async => dir.path,
        );
    final disk = await OfflineDisk.open();
    expect(disk.root.path, '${dir.path}/offline');
  });
}
