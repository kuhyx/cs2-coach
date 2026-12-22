/// The browser's file picker and download.
library;

import 'dart:async';
import 'dart:js_interop';

import 'package:web/web.dart' as web;

/// A picked file: its name, text and when it was last changed.
typedef PickedFile = ({String name, String text, DateTime modified});

/// Asks for one JSON file; null when the visitor cancels.
Future<PickedFile?> pickFile() {
  final done = Completer<PickedFile?>();
  final input = web.HTMLInputElement()
    ..type = 'file'
    ..accept = '.json,application/json';
  input
    ..onchange = (web.Event _) {
      final file = input.files?.item(0);
      if (file == null) return done.complete(null);
      unawaited(
        file.text().toDart.then(
          (text) => done.complete((
            name: file.name,
            text: text.toDart,
            modified: DateTime.fromMillisecondsSinceEpoch(file.lastModified),
          )),
        ),
      );
    }.toJS
    ..oncancel = (web.Event _) {
      done.complete(null);
    }.toJS
    ..click();
  return done.future;
}

/// Saves [text] as the file [name].
void downloadText(String name, String text) {
  final url = web.URL.createObjectURL(
    web.Blob([text.toJS].toJS, web.BlobPropertyBag(type: 'application/json')),
  );
  web.HTMLAnchorElement()
    ..href = url
    ..download = name
    ..click();
  // Not revoked at once: some browsers start reading after click() returns.
  Future<void>.delayed(
    const Duration(minutes: 1),
    () => web.URL.revokeObjectURL(url),
  );
}
