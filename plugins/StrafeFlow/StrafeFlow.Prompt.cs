// StrafeFlow: after 2 let-gos in a row, the big text names the key to tap (review 1797611987: his
// let-gos came in clusters, 7 in a row, 5 right after his best streak, 4 twice; self pace showed only
// the streak, so nothing broke a run of them). Self pace only. After the 2nd let_go row in a row the
// big streak number is swapped for the counter key of his current run, "TAP D" on an A run and "TAP A"
// on a D run (orange), for his next PromptRuns runs (each judged stop or short run is one; another
// let-go starts the count over). A clean stop from a run at speed ends it early and the streak is back.
// After LateAfter (3) late_tap rows in a row (review 1797772732: 38 of his 40 stops were late taps,
// none a let-go, so the key prompt never came) the big text prompts the roll instead, "D DOWN, THEN
// LIFT A" on an A run and "A DOWN, THEN LIFT D" on a D run (orange), for PromptRuns runs the same way;
// a stop whose gap_ms is at most GapGreenMs (a roll, Gap.cs) ends it early.
// HUD budget: the prompt replaces the streak in the same big text; no new line, no flash. Each stop row
// says "prompted" (the stop came while a prompt was shown), its "prompt_kind" ("let_go" or "late"), its
// "tap_key" and the "prompt_big" (the text and color on screen); the coach tells prompted stops from
// the rest (coach.strafeflowprompt).
using CounterStrikeSharp.API.Core;
using DrillCore;
using Color = System.Drawing.Color;

namespace StrafeFlow;

public sealed partial class Saved
{
    public int LetGos { get; set; }    // self pace: let-gos in a row
    public int LateTaps { get; set; }  // self pace: late taps in a row
    public int Prompt { get; set; }    // self pace: runs left that show the prompt
    public string PromptKind { get; set; } = "";  // "let_go" (the key to tap) or "late" (the roll)
}

public sealed partial class StrafeFlow
{
    const int PromptAfter = 2;  // let-gos in a row that bring the key
    const int LateAfter = 3;    // late taps in a row that bring the roll
    const int PromptRuns = 3;   // runs it stays for

    /// <summary>The big text at his own pace: the streak, or the prompt while prompted.</summary>
    void SelfBig(CCSPlayerController me)
    {
        var run = _phase == Phase.Stop ? _dir : _run;  // his tap itself is the other key alone: _run flips to it, _dir is the run
        var tap = _n.Prompt > 0 && run != 0;
        var (key, held) = run > 0 ? ("A", "D") : ("D", "A");
        var text = !tap ? $"{_n.Streak}" : _n.PromptKind == "late" ? $"{key} DOWN, THEN LIFT {held}" : $"TAP {key}";
        Big(me, text, tap ? Color.Orange : _gapColor);  // else his last gap's color (Gap.cs)
    }

    /// <summary>A short run is a run of the prompt too.</summary>
    void PromptShort() => _n.Prompt = Math.Max(0, _n.Prompt - 1);

    /// <summary>The stop row's prompt and the prompt after this stop.</summary>
    void PromptRow(Dictionary<string, object?> row, string result, bool self)
    {
        var prompted = self && _n.Prompt > 0;
        row["prompted"] = prompted;
        row["prompt_kind"] = prompted ? _n.PromptKind : null;
        row["tap_key"] = prompted ? (_dir > 0 ? "A" : "D") : null;
        row["prompt_big"] = prompted && ScreenText.Entity is { Enabled: true } t ? $"{t.MessageText} #{t.Color.ToArgb() & 0xFFFFFF:x6}" : null;
        if (!self) return;
        _n.LetGos = result == "let_go" ? _n.LetGos + 1 : 0;
        _n.LateTaps = result == "late_tap" ? _n.LateTaps + 1 : 0;
        if (prompted) PromptShort();
        if (_n.LetGos >= PromptAfter) (_n.Prompt, _n.PromptKind) = (PromptRuns, "let_go");
        else if (_n.LateTaps >= LateAfter) (_n.Prompt, _n.PromptKind) = (PromptRuns, "late");
        else if (_n.PromptKind == "late" ? _tapGapMs <= GapGreenMs : result == "clean" && row["in_sync"] is true) _n.Prompt = 0;
    }
}
