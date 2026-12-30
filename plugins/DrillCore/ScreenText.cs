// Big HUD text: a point_worldtext hung just ahead of his eye, moved there every tick so it
// stays put on his screen as HUD text does (this CounterStrikeSharp has no view model services
// to parent it to). CS2's center text cannot grow (PrintToCenterHtml shows only an empty box);
// kuhy, on the lineups drill: "make font size in those descriptions at least x2 bigger". It
// sits under the crosshair, centred, white on a dark box, about 2.5 times the center text's
// height. Only he sees it, never GOTV (Marks.OffTv), as with the marks.
//
// While he runs it leads the eye by Lead x his horizontal velocity (review 1798649965: with A held
// "Press, then lift." sat at 77 % of the screen's width, with D at 33 %): his client predicts his own
// movement, the text is where the server last put it, about 2 ticks behind. From 30 fps video and demo
// positions, sideways running: the lag is 0.029 s (A) and 0.031 s (D), and with 0.030 s the median offset
// is about 1 % of the width instead of 10-14 % (single frames still jitter, p90 6-9 %). Forward running
// put the text at his eye, where it blinked out, so both horizontal axes lead. No smoothing (any delay on
// the velocity fitted worse, and stops did not overshoot). Only while walking: a frozen pawn (NadeDrill's
// camera, its picture) is not predicted.
//
// In the air it leads by the vertical velocity too (review 1798454969: the sentence dropped off the bottom of
// the screen in a jumpthrow). A jumpthrow in that video fits a lag of 0.030 s, the same as running. A plain
// lead would aim under the floor just before landing (-300 u/s: 9 u, off screen again), so a fall stops at
// the height he last stood at; lower than that (off a ledge) it is not stopped.
using System.Drawing;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using Vector3 = System.Numerics.Vector3;

namespace DrillCore;

public static class ScreenText
{
    const float Dist = 7f;        // ahead of the eye
    const float Down = 2.2f;      // under the crosshair (about 17 degrees)
    const int FontSize = 160;     // rasterised at this size: big, so it stays crisp up close
    const float UnitsPerPx = 0.002125f;   // 160 px x this: a line about 2.8 degrees of his view
    const float Lead = 0.030f;    // s of his velocity the text is put ahead by

    static CPointWorldText? _text;
    static CCSPlayerController? _me;
    static string _shown = "";
    static float[]? _led;
    static float _floor;   // the height he last stood at

    /// <summary>The entity, for Marks.OffTv.</summary>
    public static CPointWorldText? Entity => _text is { IsValid: true } t ? t : null;

    /// <summary>For a self-test, since the last call: [his speed on the fastest tick walking with text, how far
    /// along it the entity then stood ahead of its place at rest (u)]; null: none.</summary>
    public static float[]? TakeLed()
    {
        var led = _led;
        _led = null;
        return led;
    }

    /// <summary>Show `text` to him ("" hides it).</summary>
    public static void Show(CCSPlayerController me, string text)
    {
        _me = me;
        if (Entity == null && text != "") Make();
        if (Entity is not { } t || text == _shown) return;
        _shown = text;
        t.MessageText = text;
        Utilities.SetStateChanged(t, "CPointWorldText", "m_messageText");
        t.Enabled = text != "";
        Utilities.SetStateChanged(t, "CPointWorldText", "m_bEnabled");
        Follow();
    }

    /// <summary>Each tick (Drill, with BigHud): the text where his view is now.</summary>
    public static void Follow()
    {
        if (Entity is not { } t || _shown == "" || _me is not { IsValid: true } me
            || me.PlayerPawn.Value is not { AbsOrigin: { } o } pawn) return;
        var e = pawn.EyeAngles;
        float p = e.X * MathF.PI / 180, w = e.Y * MathF.PI / 180;
        var fwd = new Vector3(MathF.Cos(p) * MathF.Cos(w), MathF.Cos(p) * MathF.Sin(w), -MathF.Sin(p));
        var right = new Vector3(MathF.Sin(w), -MathF.Cos(w), 0);
        var up = Vector3.Cross(right, fwd);
        var rest = new Vector3(o.X, o.Y, o.Z + pawn.ViewOffset.Z) + fwd * Dist - up * Down;
        var run = Vector3.Zero;
        var rise = 0f;
        var ground = ((PlayerFlags)pawn.Flags).HasFlag(PlayerFlags.FL_ONGROUND);
        if (ground) _floor = o.Z;
        if (pawn.ActualMoveType == MoveType_t.MOVETYPE_WALK && pawn.AbsVelocity is { } v)
        {
            run = new Vector3(v.X, v.Y, 0);
            if (!ground) rise = o.Z >= _floor ? MathF.Max(v.Z * Lead, _floor - o.Z) : v.Z * Lead;
        }
        t.Teleport(rest + run * Lead + new Vector3(0, 0, rise), new Vector3(0, e.Y + 270f, 90f - e.X), Vector3.Zero);
        var speed = run.Length();
        if (speed > (_led?[0] ?? 0f) && t.AbsOrigin is { } now)   // read back off the entity
            _led = new[] { speed, Vector3.Dot(new Vector3(now.X, now.Y, now.Z) - rest, run) / speed };
    }

    public static void Clear()
    {
        if (Entity is { } t) t.Remove();
        _text = null;
        _shown = "";
    }

    static void Make()
    {
        var t = Utilities.CreateEntityByName<CPointWorldText>("point_worldtext");
        if (t == null) return;
        t.MessageText = "";
        t.Enabled = false;
        t.FontSize = FontSize;
        t.FontName = "Arial Bold";
        t.WorldUnitsPerPx = UnitsPerPx;
        t.Fullbright = true;
        t.Color = Color.White;
        t.DrawBackground = true;
        t.BackgroundBorderWidth = 0.15f;
        t.BackgroundBorderHeight = 0.1f;
        t.JustifyHorizontal = PointWorldTextJustifyHorizontal_t.POINT_WORLD_TEXT_JUSTIFY_HORIZONTAL_CENTER;
        t.JustifyVertical = PointWorldTextJustifyVertical_t.POINT_WORLD_TEXT_JUSTIFY_VERTICAL_TOP;
        t.ReorientMode = PointWorldTextReorientMode_t.POINT_WORLD_TEXT_REORIENT_NONE;
        t.DispatchSpawn();
        _text = t;
        _shown = "";
    }
}
