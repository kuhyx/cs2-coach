/// Reviews: Claude's analysis of each drill session, its video with the
/// marked moments, and the drill changes to approve.
library;

import 'dart:async';

import 'package:cs2_coach/data/review.dart';
import 'package:cs2_coach/services/app_player.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:cs2_coach/video/review_video.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/services.dart';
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
        title: 'Empty',
        message: 'Claude',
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
                ? 'Claude …'
                : r.status == 'done'
                ? r.summary
                : 'Failed',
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

/// One review. Its video takes the whole screen, sideways, with no bar or
/// tabs: a swipe left or its Notes button goes to the analysis, a swipe down or
/// right back to the list (kuhy, 2026-12-17: "on video screen hide the top bar
/// and tabs
/// ... so user can exit only by swiping").
class ReviewScreen extends StatefulWidget {
  /// Review [id] of [store]'s state.
  const new(this.store, this.id, this.player, {super.key});

  /// The coach.
  final CoachStore store;

  /// The review's id.
  final String id;

  /// Makes the video player.
  final AppPlayerFactory player;

  @override
  State<ReviewScreen> createState() => _ReviewScreenState();
}

class _ReviewScreenState extends State<ReviewScreen>
    with SingleTickerProviderStateMixin {
  late final _tabs = TabController(length: 3, vsync: this)
    ..addListener(() => setState(() {}));
  bool? _full;

  /// Full screen (sideways, no system bars) while [full], else as before.
  void _screen(bool full) {
    if (full == _full) return;
    _full = full;
    unawaited(
      SystemChrome.setPreferredOrientations(
        full
            ? const [
                DeviceOrientation.landscapeLeft,
                DeviceOrientation.landscapeRight,
              ]
            : const [],
      ),
    );
    unawaited(
      SystemChrome.setEnabledSystemUIMode(
        full ? SystemUiMode.immersiveSticky : SystemUiMode.edgeToEdge,
      ),
    );
  }

  @override
  void dispose() {
    _screen(false);
    _tabs.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: widget.store,
    builder: (context, _) {
      final store = widget.store;
      final r = store.state!.reviews.firstWhere(
        (r) => r.id == widget.id,
        orElse: () =>
            Review(id: widget.id, drill: '', date: '', status: 'gone'),
      );
      final video = store.videoSource(r.id);
      final notes = [
        for (final t in r.right)
          (Icons.thumb_up, context.statusColors.success, t),
        for (final t in r.wrong)
          (Icons.thumb_down, context.statusColors.danger, t),
        for (final t in r.improve)
          (Icons.trending_up, Theme.of(context).colorScheme.primary, t),
        for (final t in r.next) (Icons.fitness_center, null, t),
      ];
      final full = r.hasVideo && _tabs.index == 0;
      _screen(full);
      final page = AppPage(
        name: '${r.date} · ${r.drill}',
        tabs: full
            ? null
            : TabBar(
                controller: _tabs,
                tabs: [
                  const Tab(text: 'Video'),
                  const Tab(text: 'Analysis'),
                  Tab(text: 'Changes (${r.changes.length})'),
                ],
              ),
        // Rebuilt on turning: its pages kept the sideways width and the
        // swipe to Analysis landed on Changes.
        body: TabBarView(
          key: ValueKey(full),
          controller: _tabs,
          physics: const NeverScrollableScrollPhysics(),
          children: [
            if (r.hasVideo)
              Stack(
                children: [
                  // The floating back button keeps off the video's controls.
                  Padding(
                    padding: backRoom(),
                    child: ReviewVideo(
                      player: widget.player,
                      uri: video.uri,
                      headers: video.headers,
                      moments: r.moments,
                      length: r.videoSeconds,
                      onSwipeLeft: () => _tabs.animateTo(1),
                      onSwipeAway: () => Navigator.maybePop(context),
                    ),
                  ),
                  // The swipe left alone was never found: the notes were
                  // out of reach (kuhy, 2026-12-17: "when I click on this
                  // arrow it always opens only video").
                  Positioned(
                    top: 8,
                    right: 8,
                    child: SafeArea(
                      child: FilledButton.icon(
                        key: const ValueKey('review-notes'),
                        style: AppButton.filled(AppButtonTone.onImage),
                        onPressed: () => _tabs.animateTo(1),
                        icon: const Icon(Icons.notes),
                        label: const Text('Notes'),
                      ),
                    ),
                  ),
                ],
              )
            else
              const Center(child: Empty(Icons.videocam_off, 'Video')),
            SafeArea(
              top: false,
              minimum: backRoom(),
              child: FitScreen(
                Section(
                  'Summary',
                  fill: true,
                  trailing: Text('${r.date} · ${r.drill}'),
                  children: [
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      onTap: () =>
                          showSheet(context, 'Summary', [Text(r.summary)]),
                      title: Text(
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
              ),
            ),
            SafeArea(
              top: false,
              minimum: backRoom(),
              child: FitScreen(
                FitList(
                  count: r.changes.length,
                  extent: 360,
                  item: (_, i) => _ChangeCard(store, r.changes[i]),
                ),
              ),
            ),
          ],
        ),
      );
      // Black round the video, into the strips beside a camera cutout too.
      final theme = Theme.of(context);
      return Theme(
        data: full
            ? theme.copyWith(scaffoldBackgroundColor: Colors.black)
            : theme,
        child: page,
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
          decoration: const InputDecoration(labelText: 'Changes'),
        ),
        const SizedBox(height: AppSpacing.sm),
        Wrap(
          spacing: AppSpacing.sm,
          children: [
            pick('implement', 'Implement'),
            pick('change', 'Change'),
            pick('skip', 'Skip'),
          ],
        ),
      ],
    );
  }
}
