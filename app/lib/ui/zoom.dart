/// The whole desktop UI scaled to the window (kuhy, 2026-12-19: "can we make
/// the desktop screen scalable to my 4k screen, right now it is hard to read
/// given small font size, now obviously on phone it should be adaptable").
///
/// The Linux build sees his 3840x2160 screen at 96 dpi, so every font and
/// button came out at its phone size there. On a desktop the app is laid out
/// on the window's size over [autoZoom] and scaled up by it, text, icons,
/// paddings and dialogs alike; Ctrl + / Ctrl - change it by [step] from there
/// and Ctrl 0 goes back, kept across starts, each change shown in a snack
/// bar ("Zoom 120 %"). The phone is never scaled: its
/// screens already fit it (ui/fit.dart).
library;

import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// The window size the desktop UI is laid out for at 1x: a window this big
/// or smaller is not scaled, a 4K one 2.4 times (kuhy, 2026-12-19: "It's
/// still too small for me": the first base, 1600 x 1000, made it 2.16).
const baseWindow = Size(1440, 900);

/// One Ctrl + or Ctrl - press: 10 % of the default size.
const step = 0.1;

/// His own zoom's bounds, a factor on [autoZoom].
const minZoom = 0.5;

/// See [minZoom].
const maxZoom = 2.0;

const _key = 'ui_zoom';

/// The scale for a window of [size]: 1 up to [baseWindow], then as much as
/// both its width and height allow, at most 3.
double autoZoom(Size size) {
  final s = size.width / baseWindow.width < size.height / baseWindow.height
      ? size.width / baseWindow.width
      : size.height / baseWindow.height;
  return s.clamp(1.0, 3.0);
}

/// Whether the app runs on a desktop, where it is scaled (a browser zooms
/// itself, so never there).
bool get desktop =>
    !kIsWeb &&
    switch (defaultTargetPlatform) {
      TargetPlatform.linux ||
      TargetPlatform.windows ||
      TargetPlatform.macOS => true,
      _ => false,
    };

/// [child] (the app's navigator) scaled for the window on a desktop.
class AppZoom extends StatefulWidget {
  /// Scales [child].
  const new({required this.child, super.key});

  /// What is scaled.
  final Widget child;

  @override
  State<AppZoom> createState() => _AppZoomState();
}

class _AppZoomState extends State<AppZoom> {
  double _mine = 1;

  @override
  void initState() {
    super.initState();
    if (!desktop) return;
    HardwareKeyboard.instance.addHandler(_onKey);
    unawaited(_load());
  }

  Future<void> _load() async {
    final v = (await SharedPreferences.getInstance()).getDouble(_key);
    if (v != null && mounted) {
      setState(() => _mine = v.clamp(minZoom, maxZoom));
    }
  }

  @override
  void dispose() {
    HardwareKeyboard.instance.removeHandler(_onKey);
    super.dispose();
  }

  bool _onKey(KeyEvent e) {
    // a held key repeats, so holding Ctrl + keeps growing it
    if (e is KeyUpEvent || !HardwareKeyboard.instance.isControlPressed) {
      return false;
    }
    final k = e.logicalKey;
    final to = switch (k) {
      LogicalKeyboardKey.equal ||
      LogicalKeyboardKey.add ||
      LogicalKeyboardKey.numpadAdd => _mine + step,
      LogicalKeyboardKey.minus ||
      LogicalKeyboardKey.numpadSubtract => _mine - step,
      LogicalKeyboardKey.digit0 || LogicalKeyboardKey.numpad0 => 1.0,
      _ => null,
    };
    if (to == null) return false;
    final v = (to.clamp(minZoom, maxZoom) * 10).round() / 10;
    setState(() => _mine = v);
    ScaffoldMessenger.of(context)
      ..clearSnackBars()
      ..showSnackBar(
        SnackBar(
          content: Text('Zoom ${(v * 100).round()} %'),
          duration: const Duration(seconds: 1),
        ),
      );
    unawaited(
      SharedPreferences.getInstance().then((p) => p.setDouble(_key, v)),
    );
    return true;
  }

  @override
  Widget build(BuildContext context) {
    if (!desktop) return widget.child;
    return LayoutBuilder(
      builder: (context, box) {
        final size = box.biggest;
        final s = autoZoom(size) * _mine;
        if (s == 1) return widget.child;
        final mq = MediaQuery.of(context);
        return MediaQuery(
          data: mq.copyWith(
            size: size / s,
            padding: mq.padding / s,
            viewPadding: mq.viewPadding / s,
            viewInsets: mq.viewInsets / s,
            // images and text drawn sharp at the bigger size
            devicePixelRatio: mq.devicePixelRatio * s,
          ),
          child: FittedBox(
            alignment: Alignment.topLeft,
            child: SizedBox(
              width: size.width / s,
              height: size.height / s,
              child: widget.child,
            ),
          ),
        );
      },
    );
  }
}
