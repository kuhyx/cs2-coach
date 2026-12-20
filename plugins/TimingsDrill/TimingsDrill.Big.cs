// One big sentence on the HUD (kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS
// EVERYWHERE, and the font size should be MUCH BIGGER, see how trade your mate managed that"; the trade drill's
// idea 1797711430-3). DrillCore's Drill runs BigHud + OneSentence here (Sentence.cs, ScreenText.cs): large text under
// the crosshair, one short sentence at a time. He reads "Next run: Long Doors" before a run, "Run to Long Doors in 3"
// in the countdown, "GO", "Run to Long Doors" while it runs, then the result's first line, one word and one number:
// "ON PACE 4.1s", "SLOW +1.2s", "TIME OUT", or "You didn't move: this run again". At the end "Session over: 3/5 on
// pace" or "Stopped: you didn't move twice". The route, run, par, match best, on pace and time left lines, and the
// result's detail (the time to 0.01 s, par, how far he got) go to his console. Every run row logs "hud_lines" (the most
// lines the HUD showed since the last run: 1) and "hud_result" (the result's sentence); coach.timingsbig checks both.
using System.Text.RegularExpressions;
using DrillCore;

namespace TimingsDrill;

public sealed partial class TimingsDrill
{
    public const string Again = "You didn't move: this run again", Afk = "Stopped: you didn't move twice";

    /// <summary>"LongDoors" as "Long Doors" (coach.peekreplay.pretty); no place: the route's label.</summary>
    static string Where(Route r) =>
        Regex.Replace(r.Place, @"(?<=[a-z])(?=[A-Z])|(?<=[A-Za-z])(?=\d)", " ") is { Length: > 0 } p ? p : r.Label;

    /// <summary>The HUD's one sentence while no flash is up.</summary>
    string HudBody()
    {
        if (_tally == null || Current is not { } r) return "No routes on this map yet";
        return _phase switch
        {
            Phase.Done => Over(_ended),
            Phase.Count => $"Run to {Where(r)} in {Math.Max(1, (int)MathF.Ceiling(CountLeft))}",
            Phase.Run => $"Run to {Where(r)}",
            Phase.Idle => $"Next run: {Where(r)}",
            _ => "",
        };
    }

    string Over(string why) => why == "afk" ? Afk : $"Session over: {_tally!.OnPace}/{_tally.Runs} on pace";

    /// <summary>A run's result: its sentence first, the detail (for the console) after.</summary>
    static string Result(Route r, float secs, string result)
    {
        var detail = $"\n{secs:0.00}s, par {r.ParS:0.0}s, on pace up to {r.ParS + r.TolS:0.0}s" +
                     (r.MatchS is { } m ? $", your match best {m:0.0}s" : "");
        return result switch
        {
            "timeout" => "TIME OUT" + detail,
            "on pace" => $"ON PACE {secs:0.0}s" + detail,
            _ => $"SLOW +{secs - r.ParS:0.0}s" + detail,
        };
    }

    /// <summary>A run's start: the lines the HUD left out, on his console.</summary>
    void ConsoleLine(Route r) =>
        _d.Console($"{string.Join(" | ", Sentence.Lines(_tally!.Line(r)))} | {_tally.Footer(_d.SecondsLeft())}");

    /// <summary>Flash `text` (its first line on the HUD) and put the HUD fields in the run's row; the lines counted
    /// start again.</summary>
    void Told(Dictionary<string, object?> row, string text, float s)
    {
        row["hud_result"] = _d.Flash(text, s);
        row["hud_lines"] = _d.ShownLines;
        _d.ResetShown();
    }
}
