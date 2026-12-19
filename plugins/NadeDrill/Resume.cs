// NadeDrill: a session that crashed goes on where it stopped (review 1797683317: it crashed at
// 863 s with spot 5 one blind land from passing). The coach gives the new session the crashed
// one's plan and its id, "resume_of" (coach.naderesume); its state, which DrillCore Keep.cs wrote
// to state.json after every row (spot, level, help step, blind lands in a row, the retest queue,
// the counts), comes back here when no state of this session is kept. The first throw's flash
// says "RESUMED: spot 5, 1 more blind land to pass". A row {"event": "resumed", "of"} tells the coach
// to score the two sessions as one (coach.nadefresh.score).
using System.Text.Json;

namespace NadeDrill;

public sealed partial class Tally
{
    /// <summary>Where a resumed session stands, for its first flash.</summary>
    public string Resumed() => $"RESUMED: spot {Current + 1}, " + (Retesting ? "its blind retest" : Level switch
    {
        "blind" or "test" => $"{InARow - Streak} more blind land{(InARow - Streak == 1 ? "" : "s")} to pass",
        "hints" => $"{InARow - Streak} more with the marks",
        _ => $"{InARow - Streak} more with the marks for 3 s",
    });
}

public sealed partial class NadeDrill
{
    string _resumed = "";   // the first flash's line after a resume

    /// <summary>The crashed session's kept state, when this session resumes it.</summary>
    void Resume()
    {
        if (_tally == null || _d.Session is not { ResumeOf: { Length: > 0 } of }) return;
        try
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(_d.Dir, "state.json")));
            var root = doc.RootElement;
            if (root.GetProperty("session").GetString() != of || root.GetProperty("state").Deserialize<Tally.Saved>() is not { } k) return;
            // the retest queue's times were the old server's clock: due by their visits, or at once
            _tally.Load(k with { Retest = k.Retest is { } r ? r with { Due = r.Due.Select(d => d with { At = -Tally.RetestWaitS }).ToList() } : null });
            _resumed = _tally.Resumed() + "\n";
            _d.Trace($"resumed {of}: {_resumed.Trim()}");
            _d.Row(new Dictionary<string, object?> { ["event"] = "resumed", ["of"] = of, ["at"] = _tally.Current + 1, ["level"] = _tally.Level });
        }
        catch (Exception ex) when (ex is IOException or JsonException or KeyNotFoundException or InvalidOperationException)
        {
            _d.Trace($"resume of {of}: no state ({ex.GetType().Name})");
        }
    }

    /// <summary>The resume's line, once.</summary>
    string Resumed()
    {
        var r = _resumed;
        _resumed = "";
        return r;
    }
}
