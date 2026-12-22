/// No browser, no files: only the web build offers them.
library;

/// A picked file: its name, text and when it was last changed.
typedef PickedFile = ({String name, String text, DateTime modified});

/// Asks for one file; null when the visitor cancels.
Future<PickedFile?> pickFile() async => null;

/// Saves [text] as the file [name].
void downloadText(String name, String text) {}
