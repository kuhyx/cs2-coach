// What the player sees: one center text block, refreshed twice a second, with an
// optional flash line (a rep's result) above the drill's own text; his chat to Claude borrows
// that line (ChatHud.cs).
using CounterStrikeSharp.API;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    string _flash = "";
    float _flashUntil;

    /// <summary>Shown when there is no session for this map.</summary>
    public string NoSession { get; init; } = "No drill session for this map (start the drill from the coach)";
    /// <summary>The drill's HUD text while a session is loaded.</summary>
    public Func<string> HudBody { get; init; } = () => "";
    /// <summary>The HUD as big text under the crosshair (ScreenText) instead of CS2's small center text.</summary>
    public bool BigHud { get; init; }

    public void Flash(string text, float s)
    {
        _flash = text;
        _flashUntil = Server.CurrentTime + s;
        _flashAt = Server.CurrentTime;
    }

    // Plain center text: PrintToCenterHtml shows only an empty white box in current CS2.
    void Hud()
    {
        Keep();
        var me = Me();
        if (me == null) return;
        if (Session == null)
        {
            if (!Elsewhere) me.PrintToCenter(NoSession);
            return;
        }
        var body = WithChat(HudBody(), Server.CurrentTime < _flashUntil ? _flash : "");  // ChatHud.cs
        if (BigHud) ScreenText.Show(me, body);
        else if (body != "") me.PrintToCenter(body);
    }
}
