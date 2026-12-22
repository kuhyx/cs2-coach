// SprayDrill: a spray from too close is stopped before it is fired, not judged "moved" after
// the magazine (session review idea 1797521996-1: 2 of 3 reps were "moved", each about 20 s at
// speed 0.3, and the warning came only after the magazine). The line: KeepShare of the spot's
// distance (KeepMinU at least), and always a little ahead of his eye on the spot. It is drawn
// on the floor as a red arc around the bot; a step sideways that keeps his distance stays
// allowed. While he is past it his gun cannot fire (its next attack tick kept ahead) and the
// HUD says "TOO CLOSE" (SprayDrill.Big.cs); a hold started there stays blocked until he lets go, even once he backs
// up (no half magazine from the line). Crossing it mid-spray ends the spray as "moved". Each
// spray row: "line" (u) and "held_off" (holds blocked from too close since the last row).
// Self-test: the first rep's line sits past his spot, so the bot playing me is held off, then F6
// (with no press in TestGiveUpS, F6 and the same again, TestTries times: one e2e's bot never fired).
// Any later rep with no shot for TestStuckS (since the spot started or his last shot): F6 too, the
// bot's AI on the spot afresh (the e2e's bot stopped shooting after a spray, a partial, or walked
// in and held off 19 times, and the session ran out its 11 min, 3 of 4 runs on 2026-12-22).
using System.Drawing;
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace SprayDrill;

public sealed partial class SprayDrill
{
    const float KeepShare = 0.8f, KeepMinU = 300f;  // the line: this share of the spot's distance (or 300 u) ...
    const float AheadU = 16f;      // ... and at least this far ahead of his eye on the spot
    const float ArcU = 96f;        // the drawn arc reaches this far to either side
    const float TestPastU = 120f;  // self-test: the first rep's line this far behind him
    const float TestHeldS = 1.5f, TestGiveUpS = 6f;  // self-test: F6 this long after the held-off press (or with none)
    const int TestTries = 3;       // self-test: reps from past the line before it gives up
    const float TestStuckS = 12f;  // self-test: F6 with no shot this long (his slowest hold seen: 9 s)
    float _line;                   // this spot's line: eye to chest (0: not known, nothing blocked)
    Vector3? _feet, _killer;       // this spot's, for the arc
    bool _close, _closeHold, _attack, _testPast;
    float _dist, _closeAt, _pastAt;
    int _heldOff, _testTries;

    /// <summary>At the spot's start (his feet after a nudge, `at`): where the line is.</summary>
    void SetLine(Spot s, Vector3? at)
    {
        _close = _closeHold = false;
        _feet = at ?? (s.Me.Pos is { Length: 3 } m ? new Vector3(m[0], m[1], m[2]) : null);
        _killer = s.Killer.Pos is { Length: 3 } k ? new Vector3(k[0], k[1], k[2]) : null;
        var line = Math.Min(s.Dist, Math.Max(KeepMinU, s.Dist * KeepShare));
        if (_feet is { } f && _killer is { } kk)
            line = Math.Min(line, Vector3.Distance(f with { Z = f.Z + 64f }, kk with { Z = kk.Z + ChestZ }) - AheadU);
        _line = Math.Max(0f, line);
        _pastAt = Server.CurrentTime;
        if (_testPast && _feet is { } tf && _killer is { } tk)
            _line = Vector3.Distance(tf with { Z = tf.Z + 64f }, tk with { Z = tk.Z + ChestZ }) + TestPastU;
        _d.Trace($"line {_line:0} u" + (_testPast ? " (self-test: past his spot)" : ""));
    }

    /// <summary>His eye nearer the chest than the line.</summary>
    bool Close(Vector3 eye) => _line > 0 && Chest() is { } c && Vector3.Distance(eye, c) < _line;

    /// <summary>Every tick of a rep: past the line, the gun held off, and the hold too.</summary>
    void Hold()
    {
        if (_d.Me() is not { } me || View() is not { } v || Chest() is not { } c) return;
        var now = Server.CurrentTime;
        _dist = Vector3.Distance(v.Eye, c);
        _close = Close(v.Eye);
        var keys = me.Pawn.Value?.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] : 0;
        var attack = (keys & PlayerButtons.Attack) != 0;
        if (attack && !_attack && _close)
        {
            _closeHold = true;
            _heldOff++;
            _closeAt = now;
            _d.Trace($"held off: {_dist:0} u from him, the line {_line:0} u");
        }
        if (!attack) _closeHold = false;
        _attack = attack;
        if (_close && _shots.Count > 0) _moved = true;  // walked in mid-spray: the rest held off
        if (_close || _closeHold) HoldFire();
        if (_testPast && (_heldOff > 0 && now - _closeAt > TestHeldS || now - _pastAt > TestGiveUpS))
        {
            _testPast = _heldOff == 0 && ++_testTries < TestTries;  // the bot playing me presses F6
            Again(skip: false);
        }
        else if (_d.Test && !_testPast && _shots.Count == 0 && now - Math.Max(_pastAt, _lastShot) > TestStuckS)
        {
            _d.Trace($"self-test: no shot in {TestStuckS:0} s, F6");
            Again(skip: false);
        }
    }

    void HoldFire()
    {
        if (Gun() is not { } w) return;
        w.NextPrimaryAttackTick = Math.Max(w.NextPrimaryAttackTick, Server.TickCount + 2);
        Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_nNextPrimaryAttackTick");
    }

    /// <summary>The line on the floor at his spot's height: a red arc around the bot.</summary>
    void DrawLine()
    {
        if (_line <= 0 || _feet is not { } f || _killer is not { } k) return;
        var dz = f.Z + 64f - (k.Z + ChestZ);
        var r = MathF.Sqrt(MathF.Max(0f, _line * _line - dz * dz));
        if (r < 1f) return;
        var a0 = MathF.Atan2(f.Y - k.Y, f.X - k.X);
        var half = MathF.Min(MathF.PI / 3f, ArcU / r);
        const int n = 10;
        Vector3 At(int i) => new(k.X + r * MathF.Cos(a0 - half + 2 * half * i / n), k.Y + r * MathF.Sin(a0 - half + 2 * half * i / n), f.Z + 2f);
        for (var i = 0; i < n; i++) Marks.Line(At(i), At(i + 1), Color.Red, 1.2f);
    }
}
