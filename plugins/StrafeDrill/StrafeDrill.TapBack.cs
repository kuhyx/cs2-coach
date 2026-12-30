// Tap-and-click reps come back after an opening that stopped at its cap (idea 1798650060-2). In that session the
// opening (StrafeDrill.Taps.cs) hit its TapMax just as it started to work (314, 100, 168 and 223 ms in the last four),
// then 46 mixed reps gave no COUNTER. So while the opening's rule is not met (TapNeed of the last TapWindow tap reps
// COUNTER; the window goes on from the opening's), the tap reps come back, at the same spot, until it is.
// kuhy: "One task per block, never mixed". The idea asked for every fifth rep; a single "Tap, click" between two
// "Strafe A-D, tap the other key, shoot" reps would mix two tasks. The same share comes as a block of its own:
// BackReps tap reps in a row after every BackEvery main reps. The HUD's one task sentence is the opening's ("Tap,
// click"), no new words; how it went is on his console. No block starts while a close pistol spot repeats a fail
// (its streak goes on first), nor in the W part or once it is due (PART 3 stays W only; a block that runs ends first).
// He skipped the spot (!skip): no more of them. They are tap reps in everything else: kind "tap", so out of the gate,
// the spot weights, the laps and the finish line. The row has "tap_back" (the block's number), and "tap_back_end":
// "clean" on the rep that met the rule; "tap_end" and Tally.TapReps stay the opening's.
// State, all in Tally and kept over a hot reload: TapEnd "cap" and the window say if they are still needed, TapBack
// when the next block starts and how much of this one is left (made at the first rep after the opening).
// Self-test: TestBackReps after every TestBackEvery; the first block releases, no tap, and is played in full; the
// second taps, so it ends clean before its last rep. Its opening ended clean, so its window starts empty.
namespace StrafeDrill;

public sealed partial class Tally
{
    /// <summary>The tap reps that come back: the next block starts at `At` main reps (Reps); `Left`: the tap reps left
    /// of the one that runs (0: none runs); `Block`: its number, the last one's between two.</summary>
    public sealed record TapBlocks(int At, int Left = 0, int Block = 0);

    /// <summary>Null until the first rep after the opening (kept over a hot reload).</summary>
    public TapBlocks? TapBack { get; private set; }

    /// <summary>`need` of the last `window` tap reps, the opening's and those that came back, were COUNTERs.</summary>
    public bool TapClean(int window, int need) => _tapLast.Count >= window && TapCounters >= need;

    /// <summary>A rep after the opening, asked in the pause before it and at its start: is it a tap rep? A block of `reps` starts after `every` main reps, if it `may`.</summary>
    public bool TapBackNow(int every, int reps, bool may)
    {
        TapBack ??= new(Reps + every);
        if (TapBack.Left == 0 && may && !_again && Reps >= TapBack.At) TapBack = TapBack with { Left = reps, Block = TapBack.Block + 1 };
        return TapBack.Left > 0;
    }

    /// <summary>A tap rep that came back ended; true: the rule is met now, the block ends with it.</summary>
    public bool TapBackPlayed(bool counter, int window, int need, int every)
    {
        TapSeen(counter, window);
        Hidden = null;  // the last main rep's parked spot has its row already (StrafeDrill.Unseen.cs)
        var clean = TapClean(window, need);
        var left = clean ? 0 : Math.Max(0, (TapBack?.Left ?? 0) - 1);
        TapBack = new(left == 0 ? Reps + every : TapBack!.At, left, TapBack?.Block ?? 1);
        return clean;
    }

    /// <summary>Self-test: the window its clean opening left starts empty, else no tap rep would come back.</summary>
    public void TestTapBack()
    {
        if (TapBack == null) _tapLast.Clear();
    }
}

public sealed partial class StrafeDrill
{
    public const int BackEvery = 20, BackReps = 5;        // a block of BackReps tap reps after BackEvery main ones: one in five
    const int TestBackEvery = 4, TestBackReps = 3;        // self-test: sooner

    bool _backRep;  // this tap rep came back after the opening

    (int Every, int Reps) BackRule => _d.Test ? (TestBackEvery, TestBackReps) : (BackEvery, BackReps);

    /// <summary>TapNext, the opening over: a tap rep that comes back, at the opening's spot?</summary>
    bool TapBackStart(Session se, int spot)
    {
        _backRep = false;
        if (_tally is not { TapEnd: { } end } t) return false;
        if (_d.Test) t.TestTapBack();
        var (window, need, _) = TapRule;
        if (end != "cap" && !_d.Test || t.TapClean(window, need) || _d.Gone.Contains(spot)) return false;
        var (every, reps) = BackRule;
        return _backRep = t.TapBackNow(every, reps, !_wBlock && !WDue(se));
    }

    /// <summary>The rep row of one, counted here.</summary>
    Dictionary<string, object?> TapBackRow(bool counter)
    {
        var (window, need, _) = TapRule;
        var clean = _tally!.TapBackPlayed(counter, window, need, BackRule.Every);
        return new() { ["tap_back"] = _tally.TapBack!.Block, ["tap_back_end"] = clean ? "clean" : null };
    }

    /// <summary>EndRep: after a block's last rep the mixed spots go on, drawn by weight.</summary>
    void TapBackRecord()
    {
        if (_tally is not { TapBack: { Left: 0 } b } t) return;
        var (window, need, _) = TapRule;
        _d.Console($"tap and click again, block {b.Block}: {t.TapCounters} of the last {window} COUNTER, "
                   + (t.TapClean(window, need) ? "no more of them, now" : $"back after {BackRule.Every} reps at") + " the mixed spots");
        t.Skip();
    }

    /// <summary>Self-test, the first block that comes back: no tap.</summary>
    bool TestBackNoTap => _backRep && _tally?.TapBack is { Block: 1 };
}
