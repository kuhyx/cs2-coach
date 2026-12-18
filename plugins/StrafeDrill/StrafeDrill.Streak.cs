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

    /// <summary>A rep starts: held while the streak lasts; the start flash says why.</summary>
    string HoldRep()
    {
        _heldS = Breaking ? HoldS : null;
        return _heldS == null ? "Strafe (A-D). He comes in when you move."
            : $"{_tally!.Streak} moving in a row: he comes {HoldS:0} s later. Strafe, tap to stop, then shoot.";
    }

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

    /// <summary>The HUD line while the streak lasts (empty otherwise).</summary>
    string StreakHud(Spot s) => !Breaking ? ""
        : $"\n{_tally!.Streak} MOVING IN A ROW · your last 0.3 s: " + (_trail is { Length: > 0 } t ? string.Join(" > ", t) : "-") +
          $" u/s (limit {s.Limit:0})\nHe comes {HoldS:0} s later: strafe, tap the other key, then shoot";

    /// <summary>Self-test, at a close pistol spot: the bot playing me keeps strafing into the shot
    /// until the streak breaks, then stops with a tap.</summary>
    bool TestStop(Spot s, int lap) => s.ClosePistol ? Breaking : (lap + _tally!.Current) % 2 == 0;

    /// <summary>Self-test, the fight at a close pistol spot: it keeps strafing (its shots move)
    /// until the streak breaks. There the killer has no weapon (Arm): at 98 units he won every
    /// rep before it fired (bot e2e), so no streak came.</summary>
    bool TestSpam(Spot s) => _d.Test && _phase == Phase.Fight && s.ClosePistol && !Breaking;

    /// <summary>Self-test, TestSpam: its sideways speed only (a teleport each tick took its aim:
    /// it never fired), flipped every 0.6 s like TestStrafe.</summary>
    void TestPush(CCSPlayerController me, Spot s, float t)
    {
        if (s.Me.Ang is not { Length: 2 } a) return;
        var yaw = a[1] * MathF.PI / 180f;
        var v = StrafeSpeed * (MathF.Sin(t * MathF.PI / 0.6f) >= 0 ? 1f : -1f);
        _testKeys = v > 0 ? PlayerButtons.Moveleft : PlayerButtons.Moveright;
        Game.Push(me, -MathF.Sin(yaw) * v, MathF.Cos(yaw) * v);
    }

    /// <summary>Self-test: a close pistol spot it is still on (a fail repeats it) is left (F7)
    /// after the held rep, or a rep there with no streak (no moving shot), so it can't take all
    /// the reps; once held, it is not played again (its fails' weight drew it 7 of 12 times and
    /// left the long spot unplayed, bot e2e).</summary>
    void TestLeave(Spot s)
    {
        if (!_d.Test || !s.ClosePistol) return;
        _testBroke |= _heldS != null;
        if (Current == s && (_heldS != null || _tally!.Streak == 0)) _tally!.Skip();
    }

    bool _testBroke;  // self-test: the streak was broken once

    /// <summary>Self-test, a rep starts: not at the close pistol spot again once its streak broke.</summary>
    void TestOnce()
    {
        if (_d.Test && _testBroke && Current is { ClosePistol: true }) _tally!.Skip();
    }
}
