import 'dart:io';

import 'package:cs2_coach/services/self_update.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const old = '/h/.local/share/cs2-coach/app.d/1/cs2_coach';
  const fresh = '/h/.local/share/cs2-coach/app.d/2/cs2_coach';

  ({SelfUpdate up, List<String> started, List<bool> quit}) make(
    String Function() installed, {
    String running = old,
    bool startFails = false,
  }) {
    final started = <String>[];
    final quit = <bool>[];
    final up = SelfUpdate(
      SelfUpdateIo(
        running: () => running,
        installed: installed,
        start: (exe) async {
          if (startFails) throw const ProcessException('x', []);
          started.add(exe);
          return null;
        },
        quit: () => quit.add(true),
      ),
    );
    return (up: up, started: started, quit: quit);
  }

  test('a newer installed build: the window starts it and quits', () async {
    final m = make(() => fresh);
    expect(await m.up.check(), isTrue);
    expect(await m.up.check(), isFalse); // already moving
    expect(
      [m.started, m.quit],
      [
        [fresh],
        [true],
      ],
    );
  });

  test('the same build, a missing link or a failed start stay put', () async {
    expect(await make(() => old).up.check(), isFalse);
    expect(
      await make(() => throw const FileSystemException('gone')).up.check(),
      isFalse,
    );
    final failed = make(() => fresh, startFails: true);
    expect(await failed.up.check(), isFalse);
    expect(failed.quit, isEmpty);
  });

  test('only an installed build checks, every few seconds', () {
    final timer = make(() => fresh).up.begin();
    expect(timer, isNotNull);
    timer!.cancel();
    expect(
      make(() => fresh, running: '/sdk/flutter_tester').up.begin(),
      isNull,
    );
    expect(
      make(() => throw const FileSystemException('none')).up.begin(),
      isNull,
    );
  });

  test('a detached start runs the program', () async {
    expect(await startDetached('/bin/true'), isA<Process>());
  });

  test("the system's: this test's executable, no installed build here", () {
    final io = SelfUpdateIo.system();
    expect(
      io.running(),
      File(Platform.resolvedExecutable).resolveSymbolicLinksSync(),
    );
    expect(
      installedPath({'HOME': '/h'}),
      '/h/.local/share/cs2-coach/app-current/cs2_coach',
    );
    expect(
      installedPath({'XDG_DATA_HOME': '/x'}),
      '/x/cs2-coach/app-current/cs2_coach',
    );
    try {
      expect(io.installed(), endsWith('/cs2_coach'));
    } on FileSystemException {
      // no installed build on this machine
    }
    expect(io.start, startDetached);
    expect(io.quit, isA<Function>());
  });
}
