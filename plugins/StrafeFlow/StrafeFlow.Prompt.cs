// StrafeFlow: after 2 let-gos in a row, the big text names the key to tap (review 1797611987: his
// let-gos came in clusters, 7 in a row, 5 right after his best streak, 4 twice; self pace showed only
// the streak, so nothing broke a run of them). Self pace only. After the 2nd let_go row in a row the
// big streak number (the result's sentence since review 1797861550, Big.cs) is swapped for the counter key of the run, "TAP D" on an A run and "TAP A"
// on a D run (orange), for his next PromptRuns runs (each judged stop or short run is one; another
// let-go starts the count over). A clean stop from a run at speed ends it early and the streak is back.
// After LateAfter (3) late_tap rows in a row (review 1797772732: 38 of his 40 stops were late taps,
// none a let-go, so the key prompt never came) the big text prompts the roll instead, "D DOWN, THEN
// LIFT A" on an A run and "A DOWN, THEN LIFT D" on a D run (orange), for PromptRuns runs the same way;
// a stop whose gap_ms is at most GapGreenMs (a roll, Gap.cs) ends it early.
// Which run it is about (review 1798649965: in the pause it followed the run key held alone last, which his
// own counter tap had just flipped, so after an A run it said "A DOWN, THEN LIFT D" right before the next
// A run, in all 12 prompted pauses): the run of a stop being judged; else a new run once one is under way
// (one run key alone, over the limit, after he was under it, so the counter key still held after a short
// run is none); else the coming side (Coming: the lead's, else the last judged run's).
// HUD budget: the prompt replaces the streak in the same big text; no new line, no flash. Each stop row
// says "prompted" (the stop came while a prompt was shown), its "prompt_kind" ("let_go" or "late"), its
// "tap_key" and the "prompt_big" (the text and color on screen), and "prompt_rest", the text the pause
// before it showed (null: none); the coach tells prompted stops from the rest (coach.strafeflowprompt).
using CounterStrikeSharp.API;
using DrillCore;

namespace StrafeFlow;

public sealed partial class Saved
{
    public int LetGos { get; set; }    // self pace: let-gos in a row
    public int LateTaps { get; set; }  // self pace: late taps in a row
    public int Prompt { get; set; }    // self pace: runs left that show the prompt
    public string PromptKind { get; set; } = "";  // "let_go" (the key to tap) or "late" (the roll)
    public int LastRun { get; set; }   // the last judged run's side (+1 D, -1 A, 0 none yet)
}

public sealed partial class StrafeFlow
{
    const int PromptAfter = 2;  // let-gos in a row that bring the key
    const int LateAfter = 3;    // late taps in a row that bring the roll
    const int PromptRuns = 3;   // runs it stays for

    int _going;      // the run under way since the last judged stop, pause or short run (0 none)
    bool _stood;     // he was under the limit since then
    string? _rest;   // the prompt the pause showed, for the next row

    /// <summary>The big text's prompt at his own pace (orange, in the result's place: Big.cs); null: none.</summary>
    string? Prompted()
    {
        if (_n.Prompt <= 0 || _d.Session is not { } s) return null;
        var run = _phase == Phase.Stop ? _dir : _going != 0 ? _going : Coming(s);
        if (run == 0) return null;
        var (key, held) = run > 0 ? ("A", "D") : ("D", "A");
        return _n.PromptKind == "late" ? $"{key} DOWN, THEN LIFT {held}" : $"TAP {key}";
    }

    /// <summary>The side the pause's prompt is about (+1 a D run, -1 an A run, 0 none): only lead-side runs
    /// are judged while the lead is on (Lead.cs).</summary>
    int Coming(Session s) => Lead(s) ? (s.LeadSide == "D" ? 1 : -1) : _n.LastRun;

    /// <summary>A tick at his own pace: the pause's text for the row, and whether a new run is under way.</summary>
    void PromptTick(PlayerButtons keys, float v, float limit)
    {
        if (_phase != Phase.Stop && _going == 0) _rest = Prompted() != null ? OnScreen() : null;
        if (v <= limit) (_going, _stood) = (0, true);
        else if (_stood && (keys == KeyOf(1) || keys == KeyOf(-1))) _going = keys == KeyOf(1) ? 1 : -1;
    }

    /// <summary>A stop or a short run is over: back to the coming side.</summary>
    void PromptPause() => (_going, _stood) = (0, false);

    static string? OnScreen() =>
        ScreenText.Entity is { Enabled: true } t ? $"{t.MessageText} #{t.Color.ToArgb() & 0xFFFFFF:x6}" : null;

    /// <summary>A short run is a run of the prompt too.</summary>
    void PromptShort()
    {
        _n.Prompt = Math.Max(0, _n.Prompt - 1);
        PromptPause();
    }

    /// <summary>The stop row's prompt and the prompt after this stop.</summary>
    void PromptRow(Dictionary<string, object?> row, string result, bool self)
    {
        var prompted = self && _n.Prompt > 0;
        row["prompted"] = prompted;
        row["prompt_kind"] = prompted ? _n.PromptKind : null;
        row["tap_key"] = prompted ? (_dir > 0 ? "A" : "D") : null;
        row["prompt_big"] = prompted ? OnScreen() : null;
        row["prompt_rest"] = _rest;
        (_rest, _n.LastRun) = (null, _dir);
        PromptPause();
        if (!self) return;
        _n.LetGos = result == "let_go" ? _n.LetGos + 1 : 0;
        _n.LateTaps = result == "late_tap" ? _n.LateTaps + 1 : 0;
        if (prompted) PromptShort();
        if (_n.LetGos >= PromptAfter) (_n.Prompt, _n.PromptKind) = (PromptRuns, "let_go");
        else if (_n.LateTaps >= LateAfter) (_n.Prompt, _n.PromptKind) = (PromptRuns, "late");
        else if (_n.PromptKind == "late" ? _tapGapMs <= GapGreenMs : result == "clean" && row["in_sync"] is true) _n.Prompt = 0;
    }
}
