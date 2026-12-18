// Big HUD text: a point_worldtext hung just ahead of his eye, moved there every tick so it
// stays put on his screen as HUD text does (this CounterStrikeSharp has no view model services
// to parent it to). CS2's center text cannot grow (PrintToCenterHtml shows only an empty box);
// kuhy, on the lineups drill: "make font size in those descriptions at least x2 bigger". It
// sits under the crosshair, centred, white on a dark box, about 2.5 times the center text's
// height. Only he sees it, never GOTV (Marks.OffTv), as with the marks.
using System.Drawing;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using Vector3 = System.Numerics.Vector3;

namespace DrillCore;

public static class ScreenText
{
    const float Dist = 7f;        // ahead of the eye
    const float Down = 2.2f;      // under the crosshair (about 17 degrees)
    const int FontSize = 160;     // rasterised at this size: big, so it stays crisp up close
    const float UnitsPerPx = 0.002125f;   // 160 px x this: a line about 2.8 degrees of his view

    static CPointWorldText? _text;
    static CCSPlayerController? _me;
    static string _shown = "";

    /// <summary>The entity, for Marks.OffTv.</summary>
    public static CPointWorldText? Entity => _text is { IsValid: true } t ? t : null;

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
        var at = new Vector3(o.X, o.Y, o.Z + pawn.ViewOffset.Z) + fwd * Dist - up * Down;
        t.Teleport(at, new Vector3(0, e.Y + 270f, 90f - e.X), Vector3.Zero);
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
