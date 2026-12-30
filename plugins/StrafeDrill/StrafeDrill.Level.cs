// A click level that steps down to 150 ms (idea 1798650060-1): the finish line was 10 COUNTERs (Goal.cs) and he got
// 0 in 45 reps; his real taps came a median 347 ms before the shot, too far from 150 to feel any progress. The
// session's "click_level" (coach.strafelevel: where his last session's reps left it, 350 at first; 0: none) is the
// tap to shot time to beat: a FAST is a real tap (PeekCounter at the shot) at most the level before a first shot not
// on the move; a COUNTER is always one. ClickNeed FASTs in the last ClickWindow reps with a shot step it down ClickStep
// ms, never under 150, and the window starts over. The finish line counts FASTs, each judged against the level it was
// shot at: a step down keeps the count. At 150 only a COUNTER counts, as before. Tap-and-click reps are left out.
// HUD budget / one sentence: "FAST 3/10" REPLACES "LATE 290 ms" or "STILL 340 ms"; a slower one keeps those, a COUNTER
// says "COUNTER 4/10" (the same count). The step goes to his console and the row: "click_level" (judged against),
// "click_next" (after it), "click_real", "fast", "fasts". Level, window and count are kept over a hot reload (Saved).
using System.Text.Json.Serialization;

namespace StrafeDrill;

public sealed partial class Session
{
    [JsonPropertyName("click_level")] public int ClickLevel { get; set; }  // the tap to shot ms to beat at first (0: none)
}

public sealed partial class Tally
{
    public const int ClickFloor = 150, ClickStep = 50, ClickNeed = 6, ClickWindow = 10;

    List<bool> _clickLast = new();  // the last reps with a shot at this level: a FAST?
    public int Click { get; private set; }  // the level now (0: not set yet)
    public int Fasts { get; private set; }  // the session's FASTs, whatever level each was shot at

    /// <summary>A rep with a shot ended at `level`; true when it stepped down.</summary>
    public bool Clicked(int level, bool fast)
    {
        Click = level;
        if (fast) Fasts++;
        _clickLast.Add(fast);
        if (_clickLast.Count > ClickWindow) _clickLast.RemoveAt(0);
        if (level <= ClickFloor || _clickLast.Count(f => f) < ClickNeed) return false;
        Click = Math.Max(ClickFloor, level - ClickStep);
        _clickLast.Clear();
        return true;
    }

    void ClickLoad(Saved k) => (Click, Fasts, _clickLast) = (k.Click, k.Fasts, k.ClickLast ?? new());
}

public sealed partial class StrafeDrill
{
    bool _clickReal;  // the first shot's last tap was a real one (PeekCounter), read at the shot

    /// <summary>The level now (0: a session without one, the finish line counts COUNTERs).</summary>
    int Level => _tally is { Click: > 0 and var now } ? now : _d.Session?.ClickLevel ?? 0;

    /// <summary>The finish line counts FASTs (the level is above a COUNTER's 150).</summary>
    bool FastLine => Level > Tally.ClickFloor;

    /// <summary>StopKind, the first shot: later taps are not its own.</summary>
    void ClickShot() => _clickReal = PeekCounter();

    /// <summary>This rep is a FAST at the level now (not after it was recorded).</summary>
    bool Fast => Level > 0 && !_tapRep && _stop != "moving" && _speed <= Current?.Limit
        && (_stop == "counter" || FastLine && _clickReal && _tapMs <= Level);

    /// <summary>A FAST's sentence (a COUNTER keeps its word); null: the usual one.</summary>
    string? FastHud() => Goal > 0 && Fast && _stop != "counter" ? $"FAST {LineNow(true)}/{Goal}" : null;

    /// <summary>The rep row's fields; the rep is counted here (once, before Tally.Record).</summary>
    Dictionary<string, object?> LevelRow()
    {
        if (Level is not (> 0 and var level) || _tapRep || _tally == null) return new();
        var fast = Fast;
        if (_speed != null && _tally.Clicked(level, fast)) _d.Console($"click level {level} > {_tally.Click} ms");
        return new() { ["click_level"] = level, ["click_next"] = Level, ["click_real"] = _speed != null ? _clickReal : null, ["fast"] = fast, ["fasts"] = _tally.Fasts };
    }
}
