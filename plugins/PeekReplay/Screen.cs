// What the player sees: one center text line block, refreshed twice a second.
using CounterStrikeSharp.API;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    void Flash(string text, float s)
    {
        _flash = text;
        _flashUntil = Server.CurrentTime + s;
    }

    // Plain center text: PrintToCenterHtml shows only an empty white box in current CS2.
    void Hud()
    {
        var me = Me();
        if (me == null) return;
        if (_session == null || _progress == null)
        {
            me.PrintToCenter("PeekReplay: no peek session for this map (start the drill from the coach)");
            return;
        }
        if (_progress.Count == 0)
        {
            me.PrintToCenter("PeekReplay: no lost duels with a replay on this map yet");
            return;
        }
        var left = _session.Minutes * 60 - (_sessionStart is { } t0 ? Now() - t0 : 0);
        string body;
        if (_phase == Phase.Done)
            body = _progress.Done
                ? $"All {_progress.Count} spots cleared: session complete"
                : $"Time's up: {_progress.ClearedCount}/{_progress.Count} spots cleared";
        else
            body = _progress.Line(Current!.Label) + "\n" + _progress.Footer(left);
        if (Server.CurrentTime < _flashUntil) body = _flash + "\n" + body;
        me.PrintToCenter(body);
    }
}
