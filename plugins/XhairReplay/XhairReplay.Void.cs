// XhairReplay: a rep he starts in view of: the bot holds fire until the grace runs out (idea 1797771641-2;
// review 1797771641, Dust2: spot 14, a 43° flick with a 0.61 s grace, died 0.2 s in with no shot twice;
// spot 1, a 108° flick with a 1.15 s grace, died at 1.02 s with no shot twice; all "saw you").
// A rep in view from the start ("start_visible") has a grace (a flick's 0.25 + startOff/120 s, Aim.FlickGrace,
// idea 1797519772-2); the bot is released no earlier than that grace plus FlickHoldS (FlickHold, checked where
// OnTick engages it). His hit on the bot still releases it at once (he started the fight). If he dies before
// the grace ran out anyway, the rep could not be won: its row says "void", it counts nowhere (no recent, no
// streak, no test-lap step, no hint or place rep used; coach.xhairvoid leaves it out of the score) and the same
// spot is played again. One sentence: the void line replaces the rep's result line, the detail goes to his console.
// Rows: "fire_from" (s into the rep the bot may first fire; null: not in view from the start), "engaged_s" and
// "engaged_by" (when and why the bot was released; null: never).
using CounterStrikeSharp.API;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    const float FlickHoldS = 0.2f;
    float? _engagedT;           // the bot released (bot_stop 0), s into the rep; null: not yet
    string _engagedBy = "";

    /// <summary>The earliest the bot may fire: in a rep he started in view of, the grace plus FlickHoldS.</summary>
    float FlickHold() => _startVisible ? _repStart + _grace + FlickHoldS : 0;

    /// <summary>He died in a rep he started in view of, before its grace ran out: no fair rep.</summary>
    bool VoidRep() => _startVisible && Server.CurrentTime - _repStart < _grace;

    /// <summary>Engage released the bot (Engage's why).</summary>
    void Released(string why)
    {
        _engagedT = Server.CurrentTime - _repStart;
        _engagedBy = why;
    }

    Dictionary<string, object?> VoidRow() => new()
    {
        ["fire_from"] = _startVisible ? Math.Round(_grace + FlickHoldS, 2) : null,
        ["engaged_s"] = _engagedT is { } e ? Math.Round(e, 2) : null,
        ["engaged_by"] = _engagedT != null ? _engagedBy : null,
    };

    /// <summary>After a void rep's row: nothing counted, the same spot again after the pause.</summary>
    void VoidEnd(Spot s)
    {
        var t = Server.CurrentTime - _repStart;
        _d.Console($"void: died {t:0.00}s in, before the {_grace:0.00}s grace (bot released {_engagedT:0.00}s, {_engagedBy}): spot {_tally!.Current + 1} again");
        _played = _tally.Line(s);
        _note = $"VOID {t:0.0} s: same spot again";
        HideHint();
        RepOver();  // XhairReplay.Safety.cs
        if (_d.TimeUp())
        {
            Finish("timeup");
            return;
        }
        _phase = Phase.Pause;
        Later(PauseS);
    }
}
