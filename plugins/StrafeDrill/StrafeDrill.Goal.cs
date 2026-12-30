// A finish line in COUNTERs (idea 1797861631-1, review 1797861631: he called this the worst drill; the taps ran
// on a clock and 85 of 88 judged shots were no COUNTER, so nothing showed he was getting closer to done). The
// session's "counter_target" (coach.strafegoal: 10 at first, 5 more each time a session reached it; 0: the clock
// only) is how many COUNTERs end the taps: a COUNTER's one sentence says "COUNTER 3/10" in place of its ms (the ms
// stays on his console and in the row's tap_ms), the other results keep theirs. The COUNTER that reaches it ends
// the session "complete" (the coach logs it, the day is done); the minutes stay the upper limit ("timeup"), and
// with under LastS of them left the taps go on until they are in (GoalEnds).
// A COUNTER is the gate's: the other key tapped within CounterS, not moving at the shot (Outcome.Counter).
// Every rep row says "counter_target" and "counters" (this one's too), the end row "goal_met" as well.
// Until his click level is down to 150 ms the line counts FASTs in their place (StrafeDrill.Level.cs).
// HUD budget / one sentence: no new line; the title card names the target, the end screen says it was met.
using System.Text.Json.Serialization;

namespace StrafeDrill;

public sealed partial class Session
{
    [JsonPropertyName("counter_target")] public int CounterTarget { get; set; }  // COUNTERs that end it (0: none)
}

public sealed partial class Tally
{
    public int Counters => _counter;  // the session's COUNTERs so far (A/D and W/S)
}

public sealed partial class StrafeDrill
{
    int Goal => _d.Session?.CounterTarget ?? 0;

    /// <summary>The session's COUNTERs, this rep's too (`counted`: it was one, Record not run yet).</summary>
    int CountersNow(bool counted) => (_tally?.Counters ?? 0) + (counted ? 1 : 0);

    /// <summary>What the finish line counts so far, this rep too if `counted`: the FASTs, with no click level the COUNTERs.</summary>
    int LineNow(bool counted) => Level > 0 ? (_tally?.Fasts ?? 0) + (counted ? 1 : 0) : CountersNow(counted);

    string LineWord => FastLine ? "FAST" : "COUNTER";

    /// <summary>The target was reached (after Record).</summary>
    bool GoalMet => Goal > 0 && LineNow(false) >= Goal;

    const double LastS = 300;  // no other session for less than this (kuhy, 2026-12-30: "just continue the drill until I do 3 minutes")

    /// <summary>The target was reached and what is left is worth a session of its own.</summary>
    bool GoalEnds => GoalMet && _d.SecondsLeft() >= LastS;

    /// <summary>A COUNTER's sentence: "COUNTER 3/10" with a target, else (or a tap rep: it counts nothing, StrafeDrill.Taps.cs) its ms as before.</summary>
    string CounterHud() => Goal > 0 && !_tapRep ? $"COUNTER {LineNow(true)}/{Goal}" : _tapMs is { } t ? $"COUNTER {t:0} ms" : "COUNTER";

    /// <summary>The title card of the taps.</summary>
    string TitleCard() => Goal > 0 && FastLine ? $"PART 2: {Goal} FASTs to finish: strafe A-D, tap the other key, shoot within {Level} ms"
        : Goal > 0 ? $"PART 2: {Goal} COUNTERs to finish: strafe A-D, tap the other key, shoot"
        : "PART 2: strafe A-D, tap the other key, then shoot";

    /// <summary>The end screen's sentence once the target was met (null: the usual one).</summary>
    string? GoalDone() => GoalMet ? $"Done: {Goal}/{Goal} {LineWord}s" : null;

    /// <summary>The rep row's fields: the target and the COUNTERs so far, this rep's too.</summary>
    Dictionary<string, object?> GoalRow(bool counted) => Goal > 0
        ? new Dictionary<string, object?> { ["counter_target"] = Goal, ["counters"] = CountersNow(counted) }.Concat(LevelRow()).ToDictionary(x => x.Key, x => x.Value) : new();

    /// <summary>The end row, with the target's fields added.</summary>
    Dictionary<string, object?> GoalEnd(Dictionary<string, object?> row)
    {
        if (Goal > 0) (row["counter_target"], row["counters"], row["goal_met"]) = (Goal, CountersNow(false), GoalMet);
        if (Goal > 0 && Level > 0) (row["click_level"], row["fasts"]) = (Level, _tally?.Fasts ?? 0);
        return row;
    }
}
