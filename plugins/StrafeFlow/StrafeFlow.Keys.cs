// StrafeFlow: a stop timed from his keys, not from the STOP cue (review 1797522918: the 0.15 s from
// the cue held his reaction to it, ~0.2-0.25 s, so no human stop could be clean; the bot passed only
// by reacting at 0 ms, and his best taps, 288 and 363 ms, scored "slow" like 900 ms releases).
// Each tick the pawn's A/D buttons are read. After STOP:
//   react_ms  STOP to his first key event: the counter key down or the run key up
//   decel_ms  from the key that stopped him (his counter press, else the run key's release) to under
//             the limit
// Clean: he pressed the counter key (A after D, D after A) before he got under the limit and got
// under it within the level's StopS of that press (normal 0.15 s), staying there. Under the limit
// with no counter press is "let_go": he only let go of the run key. Each stop row adds react_ms,
// decel_ms, "counter" (he pressed it) and "keys" (his buttons were read). If they can't be read (no
// A/D seen down through the run), the stop is judged from the cue as before with ReactS more for
// his reaction (normal 0.45 s), react_ms and decel_ms null.
// Self-test: the bot holds its run key and keeps running TestReactS (0.25 s, a human reaction) after
// STOP, then taps the counter key and stops dead, or every third stop only lets go. It runs in place
// (held where its run began, at the run's speed): on the test map's spawn a wall stands 93 u to its
// left, and the 0.25 s more at speed ran it into the wall (no_move, or under before the tap).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    const float ReactS = 0.3f;       // buttons unread: the cue's StopS plus this for his reaction
    const float TestReactS = 0.25f;  // the self-test bot's reaction to STOP
    const PlayerButtons AD = PlayerButtons.Moveleft | PlayerButtons.Moveright;

    PlayerButtons _keys, _testKeys;  // A/D held at the last tick; the self-test bot's
    bool _keysSeen;                  // A or D seen down since the cue: his buttons can be read
    float? _counterAt, _releaseAt;   // after STOP: the counter key went down; the run key came up
    System.Numerics.Vector3? _pin;   // the self-test bot's place while it runs
    int? _reactMs, _decelMs;         // the judged stop's

    static PlayerButtons KeyOf(int dir) => dir > 0 ? PlayerButtons.Moveright : PlayerButtons.Moveleft;
    static string Name(int dir) => dir > 0 ? "D" : "A";

    /// <summary>His A/D now: after STOP the counter key's press and the run key's release.</summary>
    void Watch(CCSPlayerController me, float now)
    {
        var keys = Keys(me);
        if (_phase == Phase.Move && keys != 0) _keysSeen = true;
        if (_phase == Phase.Stop)
        {
            if (_counterAt == null && (keys & ~_keys & KeyOf(-_dir)) != 0) _counterAt = now;
            if (_releaseAt == null && (keys & KeyOf(_dir)) == 0) _releaseAt = now;
        }
        _keys = keys;
    }

    /// <summary>His A/D held now (the self-test: its bot's).</summary>
    PlayerButtons Keys(CCSPlayerController me) =>
        _d.Test ? _testKeys : me.Pawn.Value?.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] & AD : 0;

    /// <summary>STOP: no key event yet.</summary>
    void Armed() => _counterAt = _releaseAt = null;

    /// <summary>He held under the limit from under: clean, slow (countered, but slower than the
    /// level's StopS from the press), let_go (no counter press), or early (he slowed before STOP).</summary>
    string Stopped(Session s, float under)
    {
        if (_cueSpeed < AtSpeed * s.Top) return "early";
        if (!_keysSeen) return under - _stopAt <= L.StopS + ReactS ? "clean" : "slow";
        if (_counterAt is not { } c || c > under) return "let_go";
        return under - c <= L.StopS ? "clean" : "slow";
    }

    /// <summary>The judged stop's react_ms and decel_ms (null: no key event, or under before it).</summary>
    void Timed()
    {
        static int? Ms(float? a, float? b) => a is { } x && b is { } y && y >= x ? (int)Math.Round((y - x) * 1000) : null;
        var first = _counterAt is { } c && _releaseAt is { } r ? Math.Min(c, r) : _counterAt ?? _releaseAt;
        var key = _counterAt <= _underAt ? _counterAt : _releaseAt;
        _reactMs = _keysSeen ? Ms(_stopAt, first) : null;
        _decelMs = _keysSeen ? Ms(key, _underAt) : null;
    }

    /// <summary>The stop row's key fields.</summary>
    void KeyRow(Dictionary<string, object?> row)
    {
        row["react_ms"] = _reactMs;
        row["decel_ms"] = _decelMs;
        row["counter"] = _keysSeen && _counterAt <= (_underAt ?? float.MaxValue);
        row["keys"] = _keysSeen;
    }

    /// <summary>What the HUD says after the stop.</summary>
    string Said(string result, int? ms)
    {
        string run = Name(_dir), other = Name(-_dir), react = _reactMs is { } r ? $" (reaction {r} ms)" : "";
        return result switch
        {
            "clean" => $"CLEAN {_decelMs ?? ms} ms{(_decelMs != null ? " from your tap" : "")}{react}",
            "slow" when _decelMs is { } d => $"SLOW {d} ms from your tap: let go of {run} as you tap {other}",
            "slow" => $"SLOW {ms} ms: tap the other key, don't just let go",
            "let_go" => $"LET GO: tap {other} to stop dead, don't just let go of {run}",
            "overshoot" => "OVERSHOOT: tap the other key shorter",
            "late" => "LATE: stop as soon as you hear STOP",
            _ => $"EARLY: you slowed before STOP, hold {run} until you hear it",
        };
    }

    /// <summary>Self-test: the bot runs on the cue, keeps running TestReactS after STOP, then taps
    /// the counter key and stops dead, or every third stop only lets go. It runs in place.</summary>
    void TestMove(CCSPlayerPawn pawn, Session s, float now)
    {
        if (Self(s)) { SelfBot(pawn, s, now); return; }  // its own pace (StrafeFlow.Self.cs)
        TestTurn(pawn);  // off the axis for a few stops (StrafeFlow.Axis.cs)
        if (TestSkips()) { _testKeys = 0; return; }  // its first cue: missed (StrafeFlow.Miss.cs)
        var (_, rx, ry) = Offset(pawn, _cx, _cy);
        var reacted = _phase == Phase.Stop && now - _stopAt >= TestReactS;
        var dead = reacted && _n.Stops % 3 != 2;
        _testKeys = _phase is Phase.Move or Phase.Stop && !reacted ? KeyOf(_dir) : dead ? KeyOf(-_dir) : 0;
        if (_phase is Phase.Move or Phase.Stop && !reacted)
        {
            var o = pawn.AbsOrigin!;
            _pin ??= new System.Numerics.Vector3(o.X, o.Y, o.Z);
            pawn.Teleport(_pin, null, new System.Numerics.Vector3(rx * _dir * s.Top, ry * _dir * s.Top, 0));
            return;
        }
        _pin = null;
        if (dead) pawn.Teleport(null, null, new System.Numerics.Vector3(0, 0, 0));
    }
}
