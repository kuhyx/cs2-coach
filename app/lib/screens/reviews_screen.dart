/// Reviews: Claude's analysis of each drill session, its video with the
/// marked moments, and the drill changes to approve.
library;

import 'package:cs2_coach/data/review.dart';
import 'package:cs2_coach/services/app_player.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:cs2_coach/video/review_video.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The review list, newest first.
class ReviewsScreen extends StatelessWidget {
  /// The reviews of [store]'s state; [player] plays their videos.
  const new(this.store, this.player, {super.key});

  /// The coach.
  final CoachStore store;

  /// Makes a video player.
  final AppPlayerFactory player;

  @override
  Widget build(BuildContext context) {
    final reviews = store.state!.reviews;
    if (reviews.isEmpty) {
      return const EmptyState(
        icon: Icons.rate_review,
        title: 'No reviews yet',
        message: 'Claude reviews each drill session after it ends.',
      );
    }
    return FitList(
      count: reviews.length,
      extent: 76,
      item: (context, i) {
        final r = reviews[i];
        return ListTile(
          leading: Icon(
            r.status == 'done'
                ? Icons.rate_review
                : r.status == 'pending'
                ? Icons.hourglass_top
                : Icons.error_outline,
          ),
          title: Text('${r.date} · ${r.drill}'),
          subtitle: Text(
            r.status == 'pending'
                ? 'Claude is reviewing this session…'
                : r.status == 'done'
                ? r.summary
                : 'The review failed.',
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
          ),
          trailing: r.open > 0
              ? Badge(label: Text('${r.open}'))
              : const Icon(Icons.chevron_right),
          onTap: r.status != 'done'
              ? null
              : () => Navigator.push(
                  context,
                  MaterialPageRoute<void>(
                    builder: (_) => ReviewScreen(store, r.id, player),
                  ),
                ),
        );
      },
    );
  }
}

/// One review.
class ReviewScreen extends StatelessWidget {
  /// Review [id] of [store]'s state.
  const new(this.store, this.id, this.player, {super.key});

  /// The coach.
  final CoachStore store;

  /// The review's id.
  final String id;

  /// Makes the video player.
  final AppPlayerFactory player;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: store,
    builder: (context, _) {
      final r = store.state!.reviews.firstWhere(
        (r) => r.id == id,
        orElse: () => Review(id: id, drill: '', date: '', status: 'gone'),
      );
      final api = store.api;
      final notes = [
        for (final t in r.right) (Icons.thumb_up, AppPalette.success, t),
        for (final t in r.wrong) (Icons.thumb_down, AppPalette.danger, t),
        for (final t in r.improve) (Icons.trending_up, AppPalette.accent, t),
        for (final t in r.next) (Icons.fitness_center, null, t),
      ];
      return DefaultTabController(
        length: 3,
        child: Scaffold(
          appBar: AppBar(
            title: Text('${r.date} · ${r.drill}'),
            bottom: TabBar(
              tabs: [
                const Tab(text: 'Video'),
                const Tab(text: 'Analysis'),
                Tab(text: 'Changes (${r.changes.length})'),
              ],
            ),
          ),
          body: FitScreen(
            TabBarView(
              physics: const NeverScrollableScrollPhysics(),
              children: [
                if (r.hasVideo)
                  ReviewVideo(
                    player: player,
                    uri: api.video(r.id),
                    headers: api.config.headers,
                    moments: r.moments,
                    length: r.videoSeconds,
                  )
                else
                  const Center(child: Text('No video of this session.')),
                Section(
                  'Summary',
                  fill: true,
                  children: [
                    InkWell(
                      onTap: () =>
                          showSheet(context, 'Summary', [Text(r.summary)]),
                      child: Text(
                        r.summary,
                        maxLines: 5,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    Expanded(
                      child: FitList(
                        count: notes.length,
                        extent: 64,
                        item: (context, i) {
                          final (icon, color, text) = notes[i];
                          return ListTile(
                            contentPadding: EdgeInsets.zero,
                            leading: Icon(icon, color: color),
                            title: Text(
                              text,
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                            ),
                            onTap: () =>
                                showSheet(context, r.drill, [Text(text)]),
                          );
                        },
                      ),
                    ),
                  ],
                ),
                FitList(
                  count: r.changes.length,
                  extent: 360,
                  item: (_, i) => _ChangeCard(store, r.changes[i]),
                ),
              ],
            ),
          ),
        ),
      );
    },
  );
}

class _ChangeCard extends StatefulWidget {
  const new(this.store, this.change);

  final CoachStore store;
  final DrillChange change;

  @override
  State<_ChangeCard> createState() => _ChangeCardState();
}

class _ChangeCardState extends State<_ChangeCard> {
  late final _note = TextEditingController(text: widget.change.note);

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.change;
    Widget pick(String choice, String label) {
      final on = c.choice == choice;
      void send() => runAction(
        context,
        () => widget.store.act('suggestion', {
          'id': c.id,
          'choice': choice,
          'note': _note.text,
        }),
        done: 'Saved: $label',
      );
      return on
          ? FilledButton(onPressed: send, child: Text(label))
          : OutlinedButton(onPressed: send, child: Text(label));
    }

    return Section(
      '${c.drill}: ${c.title}',
      children: [
        Text(c.change),
        const SizedBox(height: AppSpacing.xs),
        Text(c.why, style: Theme.of(context).textTheme.bodySmall),
        TextField(
          controller: _note,
          minLines: 1,
          maxLines: 3,
          decoration: const InputDecoration(labelText: 'Your changes'),
        ),
        const SizedBox(height: AppSpacing.sm),
        Wrap(
          spacing: AppSpacing.sm,
          children: [
            pick('implement', 'Implement'),
            pick('change', 'With my changes'),
            pick('skip', 'Skip'),
          ],
        ),
      ],
    );
  }
}
