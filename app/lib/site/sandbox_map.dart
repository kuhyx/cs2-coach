/// The browser version's own practice map, invented and drawn here: the real
/// radars and place names are Valve's and stay out of the public build.
library;

import 'dart:typed_data';
import 'dart:ui';

/// The map's id, as the match reports and the callouts quiz name it.
const sandboxMap = 'de_sandbox';

/// Each place's name and box (left, top, right, bottom) on the 1024 px radar.
const Map<String, (String, double, double, double, double)> sandboxPlaces = {
  'TSpawn': ('T Spawn', 392, 850, 632, 980),
  'Yard': ('Yard', 120, 760, 370, 920),
  'Tunnels': ('Tunnels', 90, 520, 210, 740),
  'BSite': ('B Site', 80, 240, 330, 490),
  'BackB': ('Back of B', 80, 110, 250, 220),
  'Market': ('Market', 350, 250, 520, 370),
  'Fountain': ('Fountain', 420, 610, 610, 760),
  'Middle': ('Middle', 455, 390, 575, 590),
  'Window': ('Window', 540, 250, 640, 370),
  'CTSpawn': ('CT Spawn', 430, 70, 650, 220),
  'LongHall': ('Long Hall', 830, 390, 940, 760),
  'Garage': ('Garage', 660, 790, 930, 900),
  'ASite': ('A Site', 690, 130, 940, 370),
  'Stairs': ('Stairs', 660, 460, 800, 570),
  'Balcony': ('Balcony', 700, 385, 815, 445),
};

/// The middle of a place, in radar pixels.
(double, double) centre(String place) {
  final (_, l, t, r, b) = sandboxPlaces[place]!;
  return ((l + r) / 2, (t + b) / 2);
}

/// The ways between places (both directions), drawn as corridors.
const sandboxWays = [
  ('TSpawn', 'Yard'),
  ('TSpawn', 'Fountain'),
  ('TSpawn', 'Garage'),
  ('Yard', 'Tunnels'),
  ('Tunnels', 'BSite'),
  ('BSite', 'BackB'),
  ('BSite', 'Market'),
  ('BackB', 'CTSpawn'),
  ('Fountain', 'Middle'),
  ('Middle', 'Market'),
  ('Middle', 'Window'),
  ('Middle', 'Stairs'),
  ('Window', 'CTSpawn'),
  ('CTSpawn', 'ASite'),
  ('Garage', 'LongHall'),
  ('LongHall', 'ASite'),
  ('Stairs', 'Balcony'),
  ('Balcony', 'ASite'),
];

/// The radar image: the corridors, then the places over them.
Future<Uint8List> sandboxRadar() async {
  final recorder = PictureRecorder();
  final canvas = Canvas(recorder)
    ..drawRect(
      const Rect.fromLTWH(0, 0, 1024, 1024),
      Paint()..color = const Color(0xFF15120F),
    );
  final way = Paint()
    ..color = const Color(0xFF4A423B)
    ..strokeWidth = 46
    ..strokeCap = StrokeCap.round;
  for (final (a, b) in sandboxWays) {
    final (ax, ay) = centre(a);
    final (bx, by) = centre(b);
    canvas.drawLine(Offset(ax, ay), Offset(bx, by), way);
  }
  final floor = Paint()..color = const Color(0xFF6B6058);
  final edge = Paint()
    ..color = const Color(0xFFA89B8F)
    ..style = PaintingStyle.stroke
    ..strokeWidth = 3;
  for (final (_, l, t, r, b) in sandboxPlaces.values) {
    final box = RRect.fromLTRBR(l, t, r, b, const Radius.circular(10));
    canvas
      ..drawRRect(box, floor)
      ..drawRRect(box, edge);
  }
  final picture = recorder.endRecording();
  final image = await picture.toImage(1024, 1024);
  final data = await image.toByteData(format: ImageByteFormat.png);
  image.dispose();
  picture.dispose();
  return data!.buffer.asUint8List();
}
