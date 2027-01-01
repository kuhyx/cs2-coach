// What the player sees: one center text block, with an optional flash line (a rep's result)
// above the drill's own text; his chat to Claude borrows that line (ChatHud.cs). Drawn twice a
// second, and on the tick of a flash or of a change of the drill's phase (HudPhase). Review
// 1798831481: a flash waited for the timer, so TRADE! came up to 0.5 s late while a killer fights
// 0.4 s after he sees you (3 of 7 stills 0.3 s after the cue lacked it, one still said "Aim toward").
using CounterStrikeSharp.API;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    string _flash = "";
    float _flashUntil;
    int _drawnPhase;                                       // HudPhase at the last draw
    readonly Dictionary<string, float> _shownAt = new();   // a flash's text -> when the screen got it

    /// <summary>Shown when there is no session for this map.</summary>
    public string NoSession { get; init; } = "No drill session for this map (start the drill from the coach)";
    /// <summary>The drill's HUD text while a session is loaded.</summary>
    public Func<string> HudBody { get; init; } = () => "";
    /// <summary>The HUD as big text under the crosshair (ScreenText) instead of CS2's small center text.</summary>
    public bool BigHud { get; init; }
    /// <summary>The drill's phase: on the tick it changes the HUD is drawn again, so the sentence of the phase
    /// before does not stay up till the timer (null: the timer and the flashes only).</summary>
    public Func<int>? HudPhase { get; init; }

    /// <summary>A line over the drill's text for `s` seconds, on the screen at once; returns what the HUD shows of it (OneSentence, Sentence.cs: its first line).</summary>
    public string Flash(string text, float s)
    {
        if (OneSentence) text = Said(text);
        _flash = text;
        _flashUntil = Server.CurrentTime + s;
        _flashAt = Server.CurrentTime;
        _shownAt.Remove(text);
        Draw();   // after _flashAt: the newer of it and a chat line wins (ChatHud.cs)
        return text;
    }

    /// <summary>When the big text first held the last Flash of `text` (Server.CurrentTime), null: not (yet).</summary>
    public float? ShownAt(string text) => _shownAt.TryGetValue(text, out var at) ? at : null;

    void Hud()
    {
        Keep();
        Draw();
    }

    /// <summary>Each tick, for a drill with a HudPhase.</summary>
    void DrawOnPhase()
    {
        if (HudPhase!() != _drawnPhase) Draw();
    }

    // Plain center text: PrintToCenterHtml shows only an empty white box in current CS2.
    void Draw()
    {
        _drawnPhase = HudPhase?.Invoke() ?? 0;
        var me = Me();
        if (me == null) return;
        if (Session == null)
        {
            if (!Elsewhere) me.PrintToCenter(NoSession);
            return;
        }
        var flash = Server.CurrentTime < _flashUntil ? _flash : "";
        var body = WithChat(OneSentence && flash != "" ? "" : Own(HudBody()), flash);  // ChatHud.cs; Sentence.cs
        Shown(body);
        if (BigHud) ScreenText.Show(me, body);
        else if (body != "") me.PrintToCenter(body);
        if (flash != "" && ScreenText.Entity?.MessageText == flash) _shownAt.TryAdd(flash, Server.CurrentTime);
    }
}
