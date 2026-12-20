// One big sentence on the HUD (kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS
// EVERYWHERE, and the font size should be MUCH BIGGER, see how trade your mate managed that"; the trade drill's
// idea 1797711430-3). DrillCore's Drill runs BigHud + OneSentence here (Sentence.cs, ScreenText.cs): large text under
// the crosshair, one short sentence at a time. He reads the rep's start flash ("FIRST THROW COUNTS", "REPEAT: blue
// ring, blue dot, same jump": UtilityDrill.Hud.cs), then "BLIND 2 s: CT flash from Long A" while he lines it up,
// "In the air..." and "Burning 12 HP", then the result, one word and one number: "USEFUL 2.4 s", "WASTED 12 HP",
// "SELF-FLASHED 1.1 s" or "NO BURST"; at the end "DONE: first throws useful 3/5". The spot, try, lap, goal and time
// left at each rep's start, why a throw was wasted ("MOVING 143 u/s", "340 u short-left"), the self-flash advice,
// "bots react" and the target's colours go to his console. Every throw row logs "hud_lines" (the most lines the HUD
// showed since the last throw: 1), "hud_result" (the result's sentence) and "hud_cue" (the start flash's sentence);
// coach.utilbig checks them.
using DrillCore;

namespace UtilityDrill;

public sealed partial class UtilityDrill
{
    string _cue = "";

    /// <summary>The HUD's one sentence while no flash is up.</summary>
    string HudBody()
    {
        if (_tally == null || Current is not { } s) return "No utility spots on this map yet";
        return _phase switch
        {
            Phase.Done => "DONE: " + _tally.Score,
            Phase.Ready => _shown ? "PRACTICE: does not count" : $"{s.Goal}: {s.Label}",
            Phase.Flying => "In the air...",
            Phase.Counting => s.Fire ? $"Burning {_fx.Hit:0} HP" : "",
            _ => "",
        };
    }

    /// <summary>A throw's result: its sentence first, why it was wasted and the self-flash advice (the console) after.</summary>
    string Result(Spot s, string how, Miss? miss) =>
        (how == "burst" ? _fx.Line(s) : "NO BURST") + (Why(s, miss) is { } w ? "\n" + w : "")
        + (_fx.SelfFail(s) ? "\nwasted: look away as it pops" : "");

    /// <summary>Flash `text` (its first line on the HUD) and put the HUD fields in the throw's row; the lines counted
    /// start again.</summary>
    Dictionary<string, object?> Told(Dictionary<string, object?> row, string text)
    {
        row["hud_result"] = _d.Flash(text, PauseS);
        row["hud_cue"] = _cue;
        row["hud_lines"] = _d.ShownLines;
        _d.ResetShown();
        return row;
    }

    /// <summary>A rep's start: the lines the HUD left out, on his console.</summary>
    void ConsoleLine(Spot s) =>
        _d.Console($"{_tally!.Line(s)} | try {_tally.Try + 1} | lap {_tally.Lap} | {s.Goal} | {DrillKit.Clock(_d.SecondsLeft())} left");
}
