// NadeDrill: a mixed-up lineup is caught by his aim, not only by where it burst (review 1798458821:
// on CT Spawn From Xbox he twice aimed 3.0 to 3.1° higher and 4.1 to 4.2° left of the mark, the
// waterfall lineup's angles to 0.24°. He used CT Spawn's left click, so it burst about 230 u from the
// waterfall's target, past Sets.cs WrongR: the drill said "3° LOWER, 4° more RIGHT" when the answer was
// "wrong lineup"). Any missed blind throw (tests and retests too), not shown, whose angles are within
// Deg of a sibling's on both axes and nearer to it than to its own is "wrong_lineup" on that sibling,
// whatever the click; the row's "wrong_by" says "aim" (else "burst"). An aim within Deg of its own
// lineup is an aim error, never a wrong call. In the call view his feet must be on the spot too (Feet).
// The two lineups then take turns, blind, from the spot, in the order called, thrown, thrown, called
// (and so on), so that swapping every time is no answer (review 1798456040), until each has landed
// InARow in a row (Tally.Mix; the rows' "retest_why": "wrong_call"). A turn's one sentence is the call
// and its action, "B SHORT: left click". kuhy's ladder comes
// first: the called lineup's visit ends as it would, the turns start at the next one, before any other
// retest or lineup, once both were thrown this session and neither waits for its comeback. They end
// early on MissesToSkip misses in a row at one of the two (its comeback queued, Comeback.cs), on F7, or
// on !skip of either; a throw from the exact angles (F8) counts for nothing, the same one comes again.
// Kept across a hot reload. coach.nadewrongaim stages it.
namespace NadeDrill;

public static class WrongAim
{
    public const float Deg = 1f;    // degrees off a sibling's angles, each axis
    public const float Feet = 64f;  // units off the spot: a sibling is thrown from there (coach.nadesets.NEAR)
    public const string Test = " (mixed up";   // the self-test's two copies' labels hold it (coach.nadewrongaim)

    /// <summary>How far his aim (`own` angles + `aim`, [dpitch, dyaw]) is from a sibling's angles
    /// `ang`, when it is that lineup's; else null.</summary>
    public static float? Of(float[]? ang, float[]? own, float[]? aim)
    {
        if (ang is not { Length: 2 } || own is not { Length: 2 } || aim is not { Length: 2 }) return null;
        if (MathF.Abs(aim[0]) <= Deg && MathF.Abs(aim[1]) <= Deg) return null;
        float p = own[0] + aim[0] - ang[0], y = (float)Proven.Wrap(own[1] + aim[1] - ang[1]);
        if (MathF.Abs(p) > Deg || MathF.Abs(y) > Deg) return null;
        var d = MathF.Sqrt(p * p + y * y);
        return d < MathF.Sqrt(aim[0] * aim[0] + aim[1] * aim[1]) ? d : null;
    }
}

public sealed partial class Tally
{
    public const string MixWhy = "wrong_call";

    /// <summary>Two mixed-up lineups: each one's lands in a row (InARow once reached: it stays), its
    /// misses in a row, and the turns thrown.</summary>
    public sealed record Mix(int Called, int Thrown, int CalledRun = 0, int ThrownRun = 0,
                             int CalledMiss = 0, int ThrownMiss = 0, int Turns = 0)
    {
        /// <summary>Called, thrown, thrown, called, ...</summary>
        public bool ThrownNext => (Turns + 1) / 2 % 2 == 1;
        public bool Has(int i) => Called == i || Thrown == i;
    }

    List<Mix> _mixes = new();   // the one being served is the first
    bool _mixing;               // this retest is one of its throws

    /// <summary>This visit is one of two mixed-up lineups' turns.</summary>
    public bool Mixing => _mixing;

    /// <summary>A pair waits for its turns (Done: the session goes on).</summary>
    public bool MixDue => _mixes.Any(MixReady);

    /// <summary>He aimed at spot `thrown` on spot `called`'s call: serve the two in turns (a pair once).</summary>
    public void Mixup(int called, int thrown)
    {
        if (called == thrown || Math.Min(called, thrown) < 0 || Math.Max(called, thrown) >= _spots) return;
        if (!_mixes.Any(m => m.Has(called) && m.Has(thrown))) _mixes.Add(new(called, thrown));
    }

    bool MixReady(Mix m) => new[] { m.Called, m.Thrown }.All(i => _order.Contains(i) && !_due.Any(d => d.Comeback && d.Spot == i));

    /// <summary>TakeRetest's first step: the pair's next turn is the current spot (true).</summary>
    bool TakeMix()
    {
        if (_mixes.FirstOrDefault(MixReady) is not { } m) return false;
        _mixes.Remove(m);
        _mixes.Insert(0, m);
        (_back, Current, Retesting, _mixing) = (Current, m.ThrownNext ? m.Thrown : m.Called, true, true);
        (Streak, MissRun, Misses, _comeback, _lapRetest, Level) = (0, 0, 0, false, false, "retest");
        return true;
    }

    /// <summary>RetestThrow's, before RetestDone: the turn's throw counted; the pair
    /// done once both landed InARow in a row, or on MissesToSkip misses in a row of one.</summary>
    void MixThrow(bool landed, bool shown, float now)
    {
        if (!_mixing || shown) return;
        int Run(int r) => r >= InARow ? r : landed ? r + 1 : 0;
        int Miss(int r) => landed ? 0 : r + 1;
        var m = _mixes[0];
        m = m.ThrownNext ? m with { ThrownRun = Run(m.ThrownRun), ThrownMiss = Miss(m.ThrownMiss) }
                         : m with { CalledRun = Run(m.CalledRun), CalledMiss = Miss(m.CalledMiss) };
        _mixes[0] = m = m with { Turns = m.Turns + 1 };
        var stuck = Math.Max(m.CalledMiss, m.ThrownMiss) >= MissesToSkip;
        if (stuck) QueueComeback(Current, now);   // Comeback.cs
        if (stuck || m.CalledRun >= InARow && m.ThrownRun >= InARow) _mixes.RemoveAt(0);
    }

    /// <summary>F7 at a turn: the pair is dropped (RetestDone ends the turn).</summary>
    void MixOff()
    {
        if (_mixing) _mixes.RemoveAt(0);
    }

    /// <summary>Lineup `i` is skipped for the session (Gone.cs): its pairs go.</summary>
    void MixGone(int i)
    {
        if (_mixing && _mixes[0].Has(i)) _mixing = false;   // the Skip after it drops no other pair
        _mixes.RemoveAll(m => m.Has(i));
    }

    /// <summary>Tally.Keep.cs, after LoadRetests.</summary>
    void LoadMix(List<Mix>? m, bool on)
    {
        _mixes = (m ?? new()).Where(x => Math.Min(x.Called, x.Thrown) >= 0 && Math.Max(x.Called, x.Thrown) < _spots).ToList();
        _mixing = on && Retesting && _mixes.Count > 0;
    }
}

public sealed partial class NadeDrill
{
    string? _wrongBy;   // how this throw's wrong lineup was caught: "aim" or "burst" (null: none)

    /// <summary>Wrong's (Sets.cs): the sibling whose angles a missed blind throw had, the nearest; else
    /// null. A sibling's angles: its set's, or its spot's of this session (his own picture, OwnPic.cs).</summary>
    Sibling? AimedAt(Spot s, bool landed)
    {
        if (landed || _shown || _view is not ("blind" or "call") || s.Set is not { } t) return null;
        if (_view == "call" && !(s.Pos is { Length: 3 } p && _feet is { } f && StandOff.Of(f, p) is { Length: 2 } o
                                 && MathF.Sqrt(o[0] * o[0] + o[1] * o[1]) <= WrongAim.Feet)) return null;
        return t.Siblings.Where(x => x.Call != t.Call)
            .SelectMany(x => new[] { x.Ang, _d.Session?.Spots.FirstOrDefault(y => y.Label == x.Label)?.Ang },
                        (x, a) => (x, d: WrongAim.Of(a, s.Ang, _aim)))
            .Where(x => x.d != null).OrderBy(x => x.d).Select(x => x.x).FirstOrDefault();
    }

    /// <summary>The start flash and the HUD at one of the pair's turns: which of the two it is, and how.</summary>
    string? MixWord(Spot s) => _tally is { Mixing: true } ? $"{s.Set?.Call ?? Name(s)}: {Action(s)}" : null;

    /// <summary>Self-test: the called copy's first throw goes off, onto its sibling's angles.</summary>
    bool TestMixed(Spot s) => s.Label.EndsWith(WrongAim.Test + ")") && _tally is { Try: 0, Retesting: false };
}
