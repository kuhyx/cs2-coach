// StrafeDrill's close pistol streak breaker (review 1797518682-5): Underpass with the CZ failed
// three times in a row (62.6, 123, 75.4 u/s) because he sped up while the spot kept repeating
// (a close pistol fail plays the spot again). After StreakN moving fails in a row there (the
// Tally's Streak), the HUD shows his speed over the last 0.3 s before the last failed shot, and
// the bot comes HoldS later on the next rep: strafe, stop with a tap, then shoot, not spam.
// The flash after each fail already says how far over and how early (StrafeDrill.Miss.cs);
// the trail is the speeds themselves, and it stays up for the whole next rep.
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const int StreakN = 2;          // moving fails in a row at a close pistol spot that break the streak
    const float HoldS = 1f;         // ...then the bot comes this much later on the next rep
    const float TrailStepS = 0.05f; // the trail: his speed every 50 ms over the last HistS

    int[]? _trail;   // his speed over the last 0.3 s before the last close pistol moving shot
    double? _heldS;  // this rep's bot came HoldS later (the streak); null: not held

    bool Breaking => _tally is { Streak: >= StreakN } && Current is { ClosePistol: true };

    /// <summary>A rep starts: held while the streak lasts (the row's held_s; nothing on the HUD).</summary>
    void HoldRep() => _heldS = Breaking ? HoldS : null;

    /// <summary>A moving shot at a close pistol spot: his speed every TrailStepS over the last
    /// HistS (the speed history), the shot's own last.</summary>
    void Trail(float speed, float now)
    {
        var steps = (int)Math.Round(HistS / TrailStepS);
        var trail = new List<int>();
        for (var k = steps; k > 0; k--)
        {
            var at = now - k * TrailStepS + 0.001f;
            float? v = null;
            foreach (var h in _hist) if (h.T <= at) v = h.V;
            if (v is { } x) trail.Add((int)Math.Round(x));
        }
        trail.Add((int)Math.Round(speed));
        _trail = trail.ToArray();
    }


    /// <summary>Self-test, at a close pistol spot: the bot playing me keeps strafing into the shot
    /// until the streak breaks, then stops with a tap.</summary>
    bool TestStop(Spot s, int lap) => s.ClosePistol ? Breaking : _fwd || _tapRep || _towardRep || (lap + _tally!.Current) % 2 == 0;  // a W rep: an S tap

    /// <summary>Self-test, the fight at a close pistol spot: it keeps strafing (its shots move)
    /// until the streak breaks. There the killer has no weapon (Arm): at 98 units he won every
    /// rep before it fired (bot e2e), so no streak came.</summary>
    bool TestSpam(Spot s) => _d.Test && _phase == Phase.Fight && s.ClosePistol && !Breaking;

    /// <summary>Self-test, TestSpam: its sideways speed only (a teleport each tick took its aim:
    /// it never fired), flipped every 0.6 s like TestStrafe. Its keys are down only while it really moves over the
    /// limit: slowed under it (a wall), a shot was "release" with a key held and no up_ms (e2e 1797949961).</summary>
    void TestPush(CCSPlayerController me, Spot s, float t)
    {
        if (s.Me.Ang is not { Length: 2 } a) return;
        var yaw = a[1] * MathF.PI / 180f;
        var v = s.Limit * 1.3f * (MathF.Sin(t * MathF.PI / 0.6f) >= 0 ? 1f : -1f);
        _testKeys = Game.Speed(me) <= s.Limit ? 0 : v > 0 ? PlayerButtons.Moveleft : PlayerButtons.Moveright;
        Game.Push(me, -MathF.Sin(yaw) * v, MathF.Cos(yaw) * v);
    }

    /// <summary>Self-test, after a rep (any spot): the close pistol spot is played until its
    /// streak breaks (at most TestTries reps: the bot playing me fires on the move or not by its
    /// own AI, mostly only in the first second, so 2 in a row is not every visit; bot e2e), the
    /// held rep is its last (it drew 7 of 12 reps and left the long spot unplayed); then a long
    /// spot, then a DM seed, once each.</summary>
    void TestLeave(Spot s)
    {
        if (!_d.Test || _d.Session is not { } session || _tally == null) return;
        if (s.ClosePistol) { _testBroke |= _heldS != null; _testTries++; }
        if (s.Dist >= LongDist) _testLong = true;
        if (s.Seed != null) _testSeeded = true;
        if (s.Peek != null) _testPeeked = true;
        if (_towardRep && _toward == true && _speed != null) _testToward = true;  // its check wants him toward the strafe
        var close = session.Spots.FindIndex(x => x.ClosePistol);
        if (close < 0 || _wBlock || Current is not { } now) return;  // the W block draws its own far spots
        if (_testBroke)
        {
            if (now.ClosePistol) _tally.Skip();
            if (!_testLong && session.Spots.FindIndex(x => x.Dist >= LongDist) is var far and >= 0) _tally.Go(far);  // its first bullet's check
            else if (!_testSeeded && session.Spots.FindIndex(x => x.Seed != null) is var sd and >= 0 && _tally.Weight(sd) > 0)
                _tally.Go(sd);  // the DM seed's check: drawn at random it was missed in an A-D half (e2e 2026-12-19)
            else TestPeek(session);  // the peeks spot's check (StrafeDrill.Peek.cs)
        }
        else if (_testTries < TestTries) _tally.Go(close);
    }

    bool _testBroke;  // self-test: the streak was broken once
    bool _testLong;   // self-test: a long spot was played
    bool _testSeeded; // self-test: a DM seed was played
    bool _testToward; // self-test: a bot-off-crosshair rep on his strafe side had its shot
    int _testTries;   // self-test: reps at the close pistol spot

    /// <summary>Self-test, the first rep: the close pistol spot.</summary>
    void TestOnce()
    {
        if (_d.Test && _tally is { Reps: 0 } && _d.Session is { } se && se.Spots.FindIndex(x => x.ClosePistol) is var c and >= 0) _tally.Go(c);
    }

    const int TestTries = 6;
}
