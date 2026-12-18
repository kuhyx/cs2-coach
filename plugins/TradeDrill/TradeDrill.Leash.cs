// He holds his spot until TRADE!, idea 1797609737-0 (review 1797609737: StartRep puts him on his spot, but nothing
// held him there through the wait; 0.3 s after the cue 5 of the 6 spot-2 frames had keys held (S, D+W, A, D+W,
// S), his position and view different every time, so those reps did not replay "you stand where you stood").
// From the rep's clock (Clock, TradeDrill.Ready.cs: after the first rep's wait for his input) to the cue, each
// tick measures his 2D distance from his spot (s.Me.Pos); over LeashU he is put back on it, its position and
// view (Game.Place), the cue comes LeashPushS later and the flash says "Hold your spot until TRADE!" (the one
// flash slot: no HUD line added; TRADE! replaces it). The row logs "drift_u" (his largest distance in that wait)
// and "leash_resets". From the cue on he moves freely. coach.tradeleash checks it.
// Self-test: the bot playing him stands still (bot_stop 1), so in the first rep's wait it is moved TestDriftU
// off its spot TestDriftAtS after the clock starts, and the leash must put it back once.
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float LeashU = 40f;        // his 2D distance from his spot in the wait: over this, back on it
    const float LeashPushS = 0.5f;   // a reset puts the cue this much later
    const float TestDriftU = 100f;   // self-test: the bot playing him moved this far off its spot
    const float TestDriftAtS = 0.3f; // ... this long after the first rep's clock started

    float _driftU;
    int _leashResets;

    /// <summary>The rep's clock starts (Clock): no drift yet; in the self-test's first rep the bot drifts.</summary>
    void ResetLeash()
    {
        (_driftU, _leashResets) = (0f, 0);
        if (!_d.Test || _progress is not { Lap: 1 } p || p.Tries.Sum() != 0) return;
        AddTimer(TestDriftAtS, () =>
        {
            if (_phase != Phase.Wait || _d.Me() is not { } me || Current?.Me is not { Pos: { Length: 3 } a } side) return;
            _d.Trace($"self-test: the bot playing him drifts {TestDriftU:0} u off its spot");
            Game.Place(me, new Side { Pos = new[] { a[0] + TestDriftU, a[1], a[2] }, Ang = side.Ang });
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>The rep row's leash fields (TradeDrill.cs EndRep).</summary>
    Dictionary<string, object?> LeashRow() => new() { ["drift_u"] = _driftU, ["leash_resets"] = _leashResets };

    /// <summary>Wait, each tick of the rep's clock: his distance from his spot; over LeashU, back on it.</summary>
    void Leash(float now)
    {
        if (_waiting || Current is not { } s || s.Me.Pos is not { Length: 3 } p
            || _d.Me() is not { } me || me.PlayerPawn.Value?.AbsOrigin is not { } o) return;
        var u = MathF.Round(MathF.Sqrt((o.X - p[0]) * (o.X - p[0]) + (o.Y - p[1]) * (o.Y - p[1])), 1);
        _driftU = MathF.Max(_driftU, u);
        if (u <= LeashU) return;
        Game.Place(me, s.Me);
        _cueAt += LeashPushS;
        _leashResets++;
        _d.Flash("Hold your spot until TRADE!", 1.5f);
        _d.Trace($"leash: {u:0} u off his spot, put back ({_leashResets}), the cue {_cueAt - now:0.00}s away");
    }
}
