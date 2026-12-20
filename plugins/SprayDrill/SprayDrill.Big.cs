// One big sentence on the HUD (kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS
// EVERYWHERE, and the font size should be MUCH BIGGER, see how trade your mate managed that"; idea 1797711430-3 did
// the trade drill). DrillCore's Drill runs OneSentence + BigHud here (Sentence.cs, ScreenText.cs): one short sentence
// in large text under the crosshair, never two. While he plays: "Spray the whole magazine in one hold" (past the red
// line "TOO CLOSE: back up behind the red line", then "Let go, then spray"); a spray's result is its first line, one
// word and one number ("First 10: 7/10 on him", "PERFECT: 30/30", "RELEASED at 14/30"). The spot, distance, gun,
// spray count, speed, median, time left, "last time", the keys and the per-10 advice go to his console (ConsoleLine
// at each spot's start and spray, a flash's rest lines: Drill.Flash). Spray rows log "hud_said" (the result's
// sentence) and "hud_lines" (the most lines the HUD showed since the last spray: 1); coach.spraybig checks them.
using DrillCore;

namespace SprayDrill;

public sealed partial class SprayDrill
{
    public const string Instruction = "Spray the whole magazine in one hold";

    /// <summary>The HUD's one sentence while no flash is up.</summary>
    string HudBody()
    {
        if (_tally == null || Current == null) return "No lost duels with a trace on this map yet";
        if (_phase == Phase.Done) return $"Session over: {_tally.Sprays} sprays";
        if (_phase == Phase.Idle) return "Spray drill: starting";
        if (_phase != Phase.Ready) return "";
        return _close ? "TOO CLOSE: back up behind the red line" : _closeHold ? "Let go, then spray" : Instruction;
    }

    /// <summary>A spray's result: its first line is the HUD's sentence, the others go to his console.</summary>
    string ResultText(string result, Spot s, int n, int hits, int first10, int? within, float cone, bool perfect,
        string advice, int shortN, int count, bool guide)
    {
        var learnt = guide ? "" : $"\nno {s.Weapon[7..]} pattern yet: empty one magazine, then the green path shows";
        var all = $"\nall {_mag}: {hits} on him · {within}/{_mag} within {cone:0.0#}° of the chest at speed {_scale:0.0#}";
        return result switch
        {
            "spray" when perfect && _scale >= 1f => $"PERFECT: {_mag}/{_mag}{all}, at full speed\n{advice}",
            "spray" when perfect => $"PERFECT: {_mag}/{_mag}{all}\nspeed {_scale:0.0#} -> {Math.Min(1f, _scale + SlowStep):0.0#}\n{advice}",
            "spray" => $"First 10: {first10}/10 on him{all}: all {_mag} within to go faster\n{advice}{learnt}",
            "released" => $"RELEASED at {n}/{_mag}\nhold the whole magazine. Reload (R), again{learnt}",
            "blocked" => BlockedText(shortN, count),
            "partial" => $"PARTIAL: {n} bullets, reload first\nstart with a full magazine: reload (R) first",
            _ => $"TOO CLOSE: stay behind the red line\nspray from {_line:0}+ u away (he is {s.Dist:0} u off your spot). F6 = back on it",
        };
    }

    /// <summary>What the HUD left out, on his console: the spot, the tally, the speed and the keys.</summary>
    void ConsoleLine(Spot s) =>
        _d.Console($"{_tally!.Resumed().Trim()} {_tally.Line(s)} | speed {_scale:0.0#} | {_tally.Footer(_d.SecondsLeft())}".Trim()
                   + " | green = where your crosshair goes, F6 = back on the spot, F7 = next spot");

    /// <summary>The spray row's HUD fields; the lines counted start again.</summary>
    void BigRow(Dictionary<string, object?> row, string said)
    {
        row["hud_said"] = said;
        row["hud_lines"] = _d.ShownLines;
        _d.ResetShown();
    }
}
