/// Files to and from the visitor's device (browser version only).
library;

export 'files_io.dart' if (dart.library.js_interop) 'files_web.dart';
