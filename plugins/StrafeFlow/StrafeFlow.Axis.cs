// StrafeFlow: a big, separate cue and a locked axis (review 1797522918: the cue, "<<< A" or STOP,
// shared one small box at the bottom centre with the stats and the last result, about 14 % of the
// frame's width; his yaw drifted a lot, the arch on his right at t=9 s, centred at t=188 s, and the
// strafe axis moved with it).
//   - Cue pace: the cue alone in big text under the crosshair (DrillCore.ScreenText), green "D  >>>"
//     or "<<<  A", red STOP, nothing between cues. The center text keeps the last result (between
//     cues) and the stats under it, small. Self pace has no cue: its big text stays the streak, white.
//   - The axis is his view's yaw at the first Begin (with the start's centre), not his view now, so
//     the cue's way back toward the start (Offset) holds however he turns.
//   - Cue pace: TurnDeg (15) or more off it, "Keep your crosshair still" flashes once per turn away
//     (again once he was back within BackDeg) and stays on the center text while he is off; a
//     "turned" row. Self pace: no warning, the axis plays no part in its judging (any way he runs).
//   - Every stop row says "yaw_off", his view's yaw from the axis (degrees, + left), "turns", his
//     warnings so far, and in cue
//     pace "cue_big", the big text and its color as he was judged ("STOP #ff0000").
// Self-test: the bot turns TestTurnDeg after stop TestTurnAt, back after stop TestTurnBack.
using System.Drawing;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;
using Vector3 = System.Numerics.Vector3;

namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    const float TurnDeg = 15f;      // his view this far off the axis: keep your crosshair still
    const float BackDeg = 10f;      // back within this: the next turn away warns again
    const int TestTurnAt = 7, TestTurnBack = 10;  // self-test: turned after this many stops, back after these
    const float TestTurnDeg = 20f;
    const string StillSay = "Keep your crosshair still: turn back to where you started";

    float _cx, _cy, _axisYaw, _yawOff;  // the start, its axis (his yaw at Begin), his view off it now
    bool _away;                          // past TurnDeg, not back within BackDeg yet
    int _turns;

    /// <summary>The first Begin: the start and its axis, once.</summary>
    void Center(CCSPlayerController me)
    {
        if (me.PlayerPawn.Value is not { AbsOrigin: { } o } pawn) return;
        (_cx, _cy, _axisYaw, _centered) = (o.X, o.Y, pawn.EyeAngles.Y, true);
    }

    /// <summary>He is this far right (+) or left (-) of where he started, along the locked axis.</summary>
    (float Off, float Rx, float Ry) Offset(CCSPlayerPawn pawn, float cx, float cy)
    {
        var yaw = _axisYaw * MathF.PI / 180f;
        float rx = MathF.Sin(yaw), ry = -MathF.Cos(yaw);
        var o = pawn.AbsOrigin!;
        return ((o.X - cx) * rx + (o.Y - cy) * ry, rx, ry);
    }

    static float Wrap(float deg) => ((deg % 360f) + 540f) % 360f - 180f;

    /// <summary>Each tick: his view off the axis; in cue pace, warned once per turn away.</summary>
    void Axis(CCSPlayerPawn pawn, Session s, float now)
    {
        _yawOff = Wrap(pawn.EyeAngles.Y - _axisYaw);
        var off = MathF.Abs(_yawOff);
        if (off < BackDeg) _away = false;
        if (_away || off < TurnDeg || Self(s)) return;
        _away = true;
        _turns++;
        _d.Trace(StillSay);  // off the HUD: one instruction line, one result line (kuhy, 2026-12-18)
        _d.Row(new Dictionary<string, object?> { ["event"] = "turned", ["yaw_off"] = MathF.Round(_yawOff), ["after"] = _n.Stops, ["turns"] = _turns, ["level"] = _n.Level });
    }

    /// <summary>The center text's line while he is turned away.</summary>
    string Still() => _away ? $"\nKeep your crosshair still ({MathF.Abs(_yawOff):0}° off)" : "";

    /// <summary>Cue pace, each tick: the cue alone, big, green to run, red to STOP.</summary>
    void BigCue(CCSPlayerController me) => Big(me, _phase switch
    {
        Phase.Move => _dir > 0 ? "D  >>>" : "<<<  A",
        Phase.Stop => "STOP",
        _ => "",
    }, _phase == Phase.Stop ? Color.Red : Color.Lime);

    /// <summary>The big text under his crosshair, in this color.</summary>
    static void Big(CCSPlayerController me, string text, Color c)
    {
        ScreenText.Show(me, text);
        ScreenText.Follow();
        if (ScreenText.Entity is not { } t || t.Color.ToArgb() == c.ToArgb()) return;
        t.Color = c;
        Utilities.SetStateChanged(t, "CPointWorldText", "m_Color");
    }

    void AxisRow(Dictionary<string, object?> row, bool self)
    {
        row["yaw_off"] = MathF.Round(_yawOff);
        row["turns"] = _turns;  // the e2e reads stop rows only: its warnings so far
        row["cue_big"] = !self && ScreenText.Entity is { Enabled: true } t ? $"{t.MessageText} #{t.Color.ToArgb() & 0xFFFFFF:x6}" : null;
    }

    /// <summary>Self-test, cue pace: the bot turns TestTurnDeg off the axis for stops TestTurnAt+1 to TestTurnBack.</summary>
    void TestTurn(CCSPlayerPawn pawn)
    {
        var yaw = _axisYaw + (_n.Stops >= TestTurnAt && _n.Stops < TestTurnBack ? TestTurnDeg : 0f);
        if (MathF.Abs(Wrap(pawn.EyeAngles.Y - yaw)) < 0.5f) return;
        pawn.Teleport(null, new Vector3(pawn.EyeAngles.X, yaw, 0), null);
        pawn.EyeAngles.Y = yaw;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_angEyeAngles");
    }
}
