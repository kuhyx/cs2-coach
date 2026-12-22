// One big sentence on the HUD (kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS
// EVERYWHERE, and the font size should be MUCH BIGGER, see how trade your mate managed that"; the trade drill's
// idea 1797711430-3). DrillCore's Drill runs BigHud + OneSentence here (Sentence.cs, ScreenText.cs). In a rep he
// reads the spot ("Spot 3/20: Long A"), after it one word and one number ("CLEAN 2°", "LOW 12u") or the one-sentence
// reason. The match angle, the spot's height bias, the median, the test clock and the time left go to his console.
// Every rep row logs "hud_said" (the result's sentence) and "hud_lines" (the most lines the HUD showed since the
// last rep's row: 1); coach.xhairbig checks both.
using CounterStrikeSharp.API;
using DrillCore;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    /// <summary>The HUD's one sentence while no flash is up.</summary>
    string HudBody()
    {
        if (_tally == null || Current is not { } s) return "No lost duels with a trace on this map yet";
        return _phase switch
        {
            Phase.Done => $"Session over: {_tally.Reps} reps",
            Phase.Afk => AwayHud(),  // XhairReplay.Away.cs
            Phase.Pause when _played != "" => _played,
            _ => PlaceHud() ?? Prompt(s),
        };
    }

    /// <summary>The rep's sentence: where he is.</summary>
    string Prompt(Spot s) => _tally!.Test.Lap > 0 ? $"TEST {_tally.Test.Rep}/{_tally.Test.Len}: {s.Label}"
        : s.Angle ? $"Turn to him: {s.Label}" : $"Spot {_tally.Current + 1}/{_d.Session!.Spots.Count}: {s.Label}";

    /// <summary>A rep's result in one sentence. A reason the judge noted (too slow, a spray, unscoped) is that
    /// sentence; else one word and one number.</summary>
    string Verdict(string result, bool clean)
    {
        var secs = Server.CurrentTime - _repStart;
        var off = _offDeg is { } d ? $" {d:0}°" : "";
        if (result is "height" or "angle") return Miss();
        if (result == "void") return $"VOID {secs:0.0} s: same spot again";
        if (result == "won_spray") return $"SPRAYED {_shots} shots";
        if (_note != "") return _note;
        return result switch
        {
            "won" => (clean ? "CLEAN" : "WON") + off,
            "timeout_unseen" => $"UNSEEN {secs:0.0} s",
            "timeout_noshot" => $"NO SHOT {secs:0.0} s",
            "timeout_missed" => $"MISSED {_shots} shots",
            _ => result.ToUpperInvariant() + off,
        };
    }

    /// <summary>A rep ended by his crosshair: how far to the side, else how far out of the height band.</summary>
    string Miss()
    {
        if (_sideOff is { } side && Math.Abs(side) > Aim.SideTol) return $"{(side > 0 ? "LEFT" : "RIGHT")} {Math.Abs(side):0}°";
        var h = _heightOff ?? 0;
        return h < 0 ? $"LOW {-h:0}u" : $"HIGH {h:0}u";
    }

    /// <summary>Set the pause's sentence and put the HUD fields in the rep's row; the lines counted start again.</summary>
    void Told(Dictionary<string, object?> row, string result, bool clean)
    {
        row["hud_said"] = _played = Verdict(result, clean);
        row["hud_lines"] = _d.ShownLines;
        _d.ResetShown();
    }

    /// <summary>A rep's start: what the HUD left out, on his console.</summary>
    void ConsoleSpot(Spot s) => _d.Console(
        $"{string.Join(" | ", Sentence.Lines(_tally!.Line(s)))} | {_tally.Footer(_d.SecondsLeft())}{IdleLine()}");

    /// <summary>A rep's detail: the judge's reason (else the spot's height bias) and the hint's note.</summary>
    void ConsoleResult(Spot s, int played)
    {
        if (_note == "") _note = _tally!.Bias(played);
        var more = string.Join(" | ", Sentence.Lines(_note + HintNote()));
        if (more != "") _d.Console($"{s.Label}: {more}");
    }
}
