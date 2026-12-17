/// Loads a match's replay, radar transform and images, then plays it.
library;

import 'dart:math' as math;
import 'dart:typed_data';

import 'package:cs2_coach/data/overview.dart';
import 'package:cs2_coach/data/replay.dart';
import 'package:cs2_coach/map/replay_view.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

typedef _Loaded = (Replay, Overview?, Uint8List?, Uint8List?);

/// Match [id]'s top-down replay, from round number [round].
class MatchMap extends StatefulWidget {
  /// A map view of match [id] on [map].
  const new({
    required this.store,
    required this.id,
    required this.map,
    this.round = 1,
    this.note,
    super.key,
  });

  /// Where the data comes from.
  final CoachStore store;

  /// The match.
  final String id;

  /// Its map, such as de_mirage.
  final String map;

  /// The round to show first (its number; the first when none has it).
  final int round;

  /// What went wrong in [round], when a flagged round opened the map.
  final String? note;

  @override
  State<MatchMap> createState() => _MatchMapState();
}

class _MatchMapState extends State<MatchMap> {
  late Future<_Loaded> _loading = _load();

  Future<_Loaded> _load() async {
    final s = widget.store;
    final replay = await s.replay(widget.id);
    final overview = (await s.overviews())[widget.map];
    if (overview == null) return (replay, null, null, null);
    final image = await s.radarImage(widget.map);
    Uint8List? lower;
    if (overview.lowerBelow != null) {
      try {
        lower = await s.radarImage('${widget.map}_lower');
      } on Exception {
        lower = null;
      }
    }
    return (replay, overview, image, lower);
  }

  @override
  Widget build(BuildContext context) => FutureBuilder<_Loaded>(
    future: _loading,
    builder: (context, snap) {
      if (snap.hasError) {
        return Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              EmptyState(
                icon: Icons.cloud_off,
                title: 'No replay',
                message: '${snap.error}',
              ),
              TextButton(
                onPressed: () => setState(() {
                  _loading = _load();
                }),
                child: const Text('Try again'),
              ),
            ],
          ),
        );
      }
      final data = snap.data;
      if (data == null) {
        return const Center(child: CircularProgressIndicator());
      }
      final (replay, overview, image, lower) = data;
      if (overview == null || image == null) {
        return const EmptyState(
          icon: Icons.map_outlined,
          title: 'No radar for this map',
          message: 'The coach has no radar image of this map yet.',
        );
      }
      return ReplayView(
        replay: replay,
        overview: overview,
        image: image,
        lowerImage: lower,
        key: ValueKey((widget.round, widget.note)),
        note: widget.note,
        initialRound: math.max(
          0,
          replay.rounds.indexWhere((r) => r.number == widget.round),
        ),
      );
    },
  );
}
