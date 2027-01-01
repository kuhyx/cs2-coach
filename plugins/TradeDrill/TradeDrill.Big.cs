// One big sentence on the HUD (kuhy, review 1797711430: "the text is barely visible", he lost reps reading 4 small
// lines; idea 1797711430-3). DrillCore's Drill runs OneSentence + BigHud here (Sentence.cs, ScreenText.cs): the screen
// shows one short sentence in large text under the crosshair, never two. Before the cue "Your mate is about to
// go down" (a hinted rep: "Killer: Long Doors, front-left", the red line's place); "TRADE!" at the cue; then, if the
// rep's green ring is up, "Walk to the green ring"; then the result (its first line: one word and one number).
// The lap, spot, band, time left and "in a row" lines, the cue's note ("looking 85° away"), the result's
// second and later lines (first shot's speed, stage, parked) go to his console, at each rep's end
// (ConsoleLine) and in a flash's own rest lines (Drill.Flash). The rep row logs "hud_cue" (what the cue put on
// the screen), "hud_cue_ms" (the cue to that text on the screen: 0, the cue's own tick) and "hud_lines" (the most
// lines the HUD showed since the last rep: 1).
// Other drills follow one by one: BigHud + OneSentence in their Drill and their flashes' lines in order.
using System.Text.RegularExpressions;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    string? _hudCue;  // the cue's sentence on the screen

    /// <summary>The HUD's one sentence while no flash is up ("" shows nothing: the fight itself).</summary>
    string HudBody()
    {
        if (_progress == null || _progress.Count == 0) return "TradeDrill: no trade chances on this map yet";
        if (_phase == Phase.Done) return WonText is { Length: > 0 } won ? won : $"Time's up: {_progress.ClearedCount}/{_progress.Count} spots cleared";
        if (_phase == Phase.Live) return _ringBeams.Count > 0 ? "Walk to the green ring" : "";
        if (_phase != Phase.Wait) return "";
        if (_gunOut) return "Gun out";  // Gun.cs: the cue waits for it
        if (_waiting && _inputAt == null) return "Ready: move to start";
        return _hint ? KillerShort(Current!.KillerLine(_progress.Places[_progress.Current])) : _scaffold ? ScaffoldLine
            : _walkSide is { } side ? $"Look {side} as you walk" : _aim is { } aim ? $"Aim toward {aim}" : "Your mate is about to go down";
    }

    /// <summary>"killer: Long Doors, 1580 u, front-left" as "Killer: Long Doors, front-left".</summary>
    static string KillerShort(string line) =>
        Regex.Replace(line, @", \d+ u", "") is { Length: > 0 } s ? char.ToUpper(s[0]) + s[1..] : "";

    /// <summary>A rep's end: the lines the HUD left out, on his console.</summary>
    void ConsoleLine(Spot s)
    {
        _d.Console($"{_progress!.Line(s.Label)} | {_progress.Footer(_d.SecondsLeft())}");
        _d.Console(Split(_killAt == null ? null : SinceCue()));  // Words.cs
    }

    /// <summary>The rep row's HUD fields; the lines counted start again.</summary>
    Dictionary<string, object?> BigRow()
    {
        var row = new Dictionary<string, object?> { ["hud_cue"] = _hudCue, ["hud_lines"] = _d.ShownLines, ["aim"] = _aim, ["look"] = _walkSide, ["saw_yaw_deg"] = _sawYaw };
        row["hud_cue_ms"] = _hudCue != null && _cueT is { } cue && _d.ShownAt(_hudCue) is { } on ? Math.Round((on - cue) * 1000.0) : null;
        _hudCue = null;
        _d.ResetShown();
        return row;
    }
}
