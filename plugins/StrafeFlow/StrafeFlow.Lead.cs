// StrafeFlow: the weak side first (review 1797611987: runs on A, stopped with D, were let-gos 41.5 % of
// the time, runs on D 31.5 %; one overall percent hid which hand-off was weak). The coach writes
// "lead_side" ("A" or "D": the side with the lower tap %) and "lead_stops" (10) into the session
// when one side was 10 points or more worse (coach.strafeflowside). At his own pace, until
// LeadStops synced stops are in, a run from the other side is not judged: it is skipped (no row;
// _n.Skipped counts them) and the result line says LEFT RUNS ONLY: stop with D (A runs: left) or the
// mirror. HUD budget: no new line or flash: the words are the instruction line's at the start and
// the result line's before the first stop and whenever he runs the wrong side; no stop is judged
// there, so they never cover a result. Each self row of such a session says "lead" (a lead stop:
// the flag before it counts) and "lead_skipped" (runs skipped so far).
using System.Text.Json.Serialization;
using DrillCore;

namespace StrafeFlow;

public sealed partial class Session
{
    [JsonPropertyName("lead_side")] public string LeadSide { get; set; } = "";  // "A" or "D": judged alone at first
    [JsonPropertyName("lead_stops")] public int LeadStops { get; set; }          // for this many synced stops
}

public sealed partial class Saved
{
    public int Skipped { get; set; }  // runs from the other side during the lead, not judged
}

public sealed partial class StrafeFlow
{
    /// <summary>The lead is on: his own pace, a lead side, fewer synced stops than LeadStops.</summary>
    bool Lead(Session s) => s.LeadSide != "" && Self(s) && _n.Synced < s.LeadStops;

    /// <summary>His run is from the side he is not judged on yet.</summary>
    bool Other(Session s) => Lead(s) && (_run > 0 ? "D" : "A") != s.LeadSide;

    /// <summary>The words for the lead side: the runs, and the key to stop with.</summary>
    string LeadText(Session s) => s.LeadSide == "A" ? "LEFT RUNS ONLY: stop with D" : "RIGHT RUNS ONLY: stop with A";

    /// <summary>The instruction line when it starts: the lead's words, else his pace's.</summary>
    string Intro(Session s) => Lead(s) ? $"PART 1: MOVE ONLY, no shooting. {LeadText(s)}" : SelfIntro;

    /// <summary>The result line at his own pace: before the first stop, the lead's words.</summary>
    string Result(Session s) => _last == "" && Lead(s) ? LeadText(s) : _last;

    /// <summary>A run from the other side, tapped or let go: not judged.</summary>
    void Skip(Session s)
    {
        _n.Skipped++;
        _last = LeadText(s);
        _d.Trace($"lead {s.LeadSide}: a run from the other side, not judged ({_n.Skipped} so far)");
        _peak = 0;
    }

    /// <summary>A self row's lead flag and the runs skipped so far (before the stop counts).</summary>
    void LeadRow(Session s, Dictionary<string, object?> row)
    {
        if (s.LeadSide == "" || row["pace"] is not "self") return;
        row["lead"] = Lead(s);
        row["lead_skipped"] = _n.Skipped;
    }
}
