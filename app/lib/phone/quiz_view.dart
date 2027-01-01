/// The screen of the phone's quizzes (economy, damage): one question, big
/// answers, and only after a miss the reason.
library;

import 'dart:async';
import 'dart:math' as math;

import 'package:cs2_coach/phone/damage.dart';
import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/phone/economy.dart';
import 'package:cs2_coach/phone/phone_run.dart';
import 'package:cs2_coach/phone/phone_store.dart';
import 'package:cs2_coach/phone/question.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The economy or the damage quiz.
class PhoneQuizScreen extends StatefulWidget {
  /// The quiz [run] is about.
  const new(this.run, {this.rng, super.key});

  /// The go at it.
  final PhoneRun run;

  /// Makes up the questions (a seeded one in tests).
  final math.Random? rng;

  @override
  State<PhoneQuizScreen> createState() => _PhoneQuizScreenState();
}

class _PhoneQuizScreenState extends State<PhoneQuizScreen> {
  late Future<Deck> _deck = _load();
  Question? _q;
  int? _picked;
  Timer? _timer;

  Future<Deck> _load() async {
    final facts = await widget.run.store.gameFacts();
    final rng = widget.rng ?? math.Random();
    final guns = facts['guns'];
    if (guns is! List || guns.isEmpty) {
      throw const FormatException('Guns: 0');
    }
    final deck = Deck(
      widget.run.drill == PhoneDrill.economy
          ? Economy(facts, rng).ask
          : Damage(facts, rng).ask,
    );
    _q = deck.next();
    return deck;
  }

  void _pick(Deck deck, int i) {
    if (_picked != null) return;
    final right = i == _q!.right;
    unawaited(widget.run.answer(context, right: right));
    setState(() => _picked = i);
    if (right) {
      _timer = Timer(rightFor, () => _next(deck));
    } else {
      deck.missed(_q!);
    }
  }

  void _next(Deck deck) => setState(() {
    _q = deck.next();
    _picked = null;
  });

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AppPage(
    name: widget.run.drill.title,
    body: SafeArea(
      top: false,
      child: Padding(
        padding: backRoom(),
        child: FitScreen(
          FutureBuilder<Deck>(
            future: _deck,
            builder: (context, snap) {
              if (snap.hasError) {
                return PhoneFailed(
                  snap.error,
                  () => setState(() {
                    // may fail before the builder listens: it shows the error
                    _deck = _load()..ignore();
                  }),
                );
              }
              final deck = snap.data;
              return deck == null
                  ? const Center(child: AppProgress())
                  : _question(deck, _q!);
            },
          ),
        ),
      ),
    ),
  );

  Widget _question(Deck deck, Question q) {
    final missed = _picked != null && _picked != q.right;
    return Padding(
      padding: const EdgeInsets.all(AppSpacing.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(
            child: Center(
              child: FittedBox(
                fit: BoxFit.scaleDown,
                child: SizedBox(
                  width: 328,
                  child: Text(
                    missed ? q.why : q.text,
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.headlineSmall,
                  ),
                ),
              ),
            ),
          ),
          ChoiceGrid(
            q.choices,
            (i) => _pick(deck, i),
            right: _picked == null ? null : q.right,
            picked: _picked,
          ),
          SizedBox(
            height: 64,
            child: Center(
              child: missed
                  ? FilledButton(
                      onPressed: () => _next(deck),
                      child: const Text('Next'),
                    )
                  : Text(widget.run.minutes),
            ),
          ),
        ],
      ),
    );
  }
}

/// Up to four big answers, two a row; once [right] is told, it turns green
/// and a wrong [picked] one red.
class ChoiceGrid extends StatelessWidget {
  /// The [choices], [onPick] with the index tapped.
  const new(
    this.choices,
    this.onPick, {
    this.right,
    this.picked,
    this.height = 72,
    super.key,
  });

  /// The answers.
  final List<String> choices;

  /// Called with the index of the one tapped.
  final void Function(int i) onPick;

  /// The right one, null while asking.
  final int? right;

  /// The one he tapped.
  final int? picked;

  /// One answer's height.
  final double height;

  /// The mark on answer [i]: right, or wrong if he tapped it.
  (IconData, Color)? _mark(BuildContext context, int i) => right == null
      ? null
      : i == right
      ? (Icons.check, context.statusColors.success)
      : i == picked
      ? (Icons.close, context.statusColors.danger)
      : null;

  @override
  Widget build(BuildContext context) => Column(
    mainAxisSize: MainAxisSize.min,
    children: [
      for (var r = 0; r < choices.length; r += 2)
        Row(
          children: [
            for (var i = r; i < math.min(r + 2, choices.length); i++)
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.all(AppSpacing.xs),
                  child: SizedBox(
                    height: height,
                    child: AppCard(
                      padding: const EdgeInsets.all(AppSpacing.xs),
                      onTap: () => onPick(i),
                      // wrapped, then shrunk: never cut
                      child: Center(
                        child: FittedBox(
                          fit: BoxFit.scaleDown,
                          child: Row(
                            children: [
                              if (_mark(context, i)
                                  case (final icon, final color)?)
                                Icon(icon, color: color),
                              ConstrainedBox(
                                constraints: const BoxConstraints(
                                  maxWidth: 144,
                                ),
                                child: Text(
                                  choices[i],
                                  textAlign: TextAlign.center,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
          ],
        ),
    ],
  );
}

/// Why a drill's data is missing, with a retry.
class PhoneFailed extends StatelessWidget {
  /// Shows [error]; [retry] loads again.
  const new(this.error, this.retry, {super.key});

  /// What went wrong.
  final Object? error;

  /// Loads again.
  final VoidCallback retry;

  @override
  Widget build(BuildContext context) => Center(
    child: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        EmptyState(
          icon: error is FormatException ? Icons.inbox : Icons.cloud_off,
          title: error is FormatException ? 'Empty' : 'Offline',
          message: switch (error) {
            FormatException(:final message) => message,
            _ => '$error',
          },
        ),
        TextButton(onPressed: retry, child: const Text('Retry')),
      ],
    ),
  );
}
