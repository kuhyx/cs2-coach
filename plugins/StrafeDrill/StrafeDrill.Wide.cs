// The bot far off his crosshair, on either side (idea 1798462069-5: in DM he clicked on the move with the enemy 45
// degrees off, on the side away from his strafe; in the 4 such stills of review 1798460611 the enemy was 20 to 26
// degrees off). One in WideOneIn of the bot-off-crosshair reps (StrafeDrill.Toward.cs) is a wide one: the bot stands
// WideMinDeg to WideMaxDeg off, on the side he strafes toward or the other one at random, with the same floor and clear
// sight checks; no place on that side: the other side; none on either: a rep of the usual 8 to 20 degrees. The bot
// reacts WideReactS later on it, so that stop, turn, shoot can win. Judged as every such rep, no HUD text of its own.
// The row: "wide" (true; false: drawn, no place on either side; null: not drawn), "wide_side" ("toward" | "away" from his strafe).
using System.Numerics;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class Tally
{
    /// <summary>The bot reacts this much later in this rep, s (set each rep, not kept).</summary>
    public float ReactMore { get; set; }
}

public sealed partial class StrafeDrill
{
    const float WideMinDeg = 20f, WideMaxDeg = 45f;
    const float WideViewDeg = 50f;  // such a bot is on his screen this far off (16:9: 53 degrees to its edge)
    const int WideOneIn = 3;
    const float WideReactS = 0.3f;
    const int TestWideTries = 6;    // self-test: reps staged for it at most

    bool? _wide;
    string? _wideSide;
    bool _testWideRep, _testWided;  // self-test: this rep is staged wide; one had its shot
    int _testWideSpot = -1, _testWides;

    void ResetWide()
    {
        (_wide, _wideSide) = (null, null);
        if (_tally != null) _tally.ReactMore = 0f;
        _testWideRep = _d.Test && _testToward && !TestWideDone && _tally?.Current == _testWideSpot;
        _testTowardRep |= _testWideRep;
    }

    /// <summary>TowardShow: the bot's feet if this is a wide rep with a place; null: a usual one.</summary>
    Vector3? WidePlace(CCSPlayerController me, Spot s)
    {
        if (_d.Test ? !_testWideRep : _rng.Next(WideOneIn) != 0) return null;
        var way = (_d.Test ? _testWides : _rng.Next(2)) % 2 == 0 ? -1 : 1;
        foreach (var w in new[] { way, -way })
        {
            if (TowardPlace(me, s, StrafeSide() * w, WideMinDeg, WideMaxDeg) is not { } at) continue;
            (_wide, _wideSide) = (true, w > 0 ? "toward" : "away");
            _tally!.ReactMore = WideReactS;
            return at;
        }
        _wide = false;
        _d.Trace("wide: no place with clear sight on either side");
        return null;
    }

    /// <summary>Self-test: the W block waits for it (StrafeDrill.TestBlock.cs).</summary>
    bool TestWideDone => _testWided || _testWides > TestWideTries;  // counted as it is staged: the last one still plays

    /// <summary>Self-test, at a rep's end once the toward rep had its shot: a plain spot next, staged wide, taking turns.</summary>
    void TestWideGo()
    {
        if (_wide == true && _speed != null) _testWided = true;
        if (TestWideDone || _wBlock || _d.Session is not { } se || _tally == null) return;
        var plain = Enumerable.Range(0, se.Spots.Count)
            .Where(i => se.Spots[i] is { ClosePistol: false, Peek: null, Seed: null } && _tally.Weight(i) > 0).ToList();
        if (plain.Count == 0) return;
        _testWideSpot = plain[^(1 + _testWides++ % plain.Count)];
        _tally.Go(_testWideSpot);
    }
}
