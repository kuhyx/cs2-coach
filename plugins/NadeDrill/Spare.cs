// NadeDrill: a session that runs out of spots fills its block (review 1797711069: the first flash
// session ended "complete" at 303 s of a 20-minute block, its plan held only 4 new spots).
// With "fill" (coach.nadespare), every spot done and more than MinLeftS left, the session's
// "spares" (the next new lineups of the unlocked technique) are appended, one {"event": "spares"}
// row; once they are used up, a blind lap of the spots passed this session (all of them if none
// passed), one throw each, as retests (Retest.cs: no score, no stage), its rows "retest_why":
// "lap", one {"event": "lap"} row each lap. The lap goes round until the clock ends it "timeup"
// ("fill_laps" > 0: that many laps, then "complete"; the self-test's 1). Kept across a hot reload.
using System.Text.Json;
using System.Text.Json.Serialization;
using CounterStrikeSharp.API;

namespace NadeDrill;

public sealed partial class Session
{
    [JsonPropertyName("spares")] public List<Spot> Spares { get; set; } = new();
    [JsonPropertyName("fill")] public bool Fill { get; set; }
    /// <summary>Blind laps once the spares are used up; 0: until the clock ends the session.</summary>
    [JsonPropertyName("fill_laps")] public int FillLaps { get; set; }
}

public sealed partial class Tally
{
    public const string LapWhy = "lap";

    /// <summary>Spares appended to the session's spots (0: none yet).</summary>
    public int SparesIn { get; private set; }
    /// <summary>Blind laps queued so far.</summary>
    public int Lap { get; private set; }

    /// <summary>`n` spots more (the spares): the next visit is the first of them.</summary>
    public void Grow(int n)
    {
        (SparesIn, _spots) = (SparesIn + n, _spots + n);
        Current = _spots - n;
    }

    /// <summary>A blind lap of `spots`, due at once, one retest each.</summary>
    public void QueueLap(IEnumerable<int> spots, float now)
    {
        Lap++;
        foreach (var i in spots.Where(i => i >= 0 && i < _spots && _due.All(d => d.Spot != i)))
            _due.Add(new Due(i, Visits, now, false, true));
    }

    bool _lapRetest;   // the retest under way is a blind-lap rep (Due.Lap)

    /// <summary>The row's "retest_why": a blind-lap rep says "lap"; a plain retest queued after the
    /// first lap keeps its own (a landed-with-marks one stays so).</summary>
    public string? Why => _lapRetest && RowWhy == LandedWithMarks ? LapWhy : RowWhy;
}

public sealed partial class NadeDrill
{
    public const double MinLeftS = 120;   // the spares only with more than this left

    /// <summary>The session is over: every spot done and nothing to fill the block with.</summary>
    bool Over(Session s) => _tally!.Done(s.Laps) && !Fill();

    /// <summary>Every spot done: the spares, else a blind lap (true: the session goes on).</summary>
    bool Fill()
    {
        if (_tally == null || _d.Session is not { Fill: true } s) return false;
        if (_tally.SparesIn == 0 && s.Spares.Count > 0 && _d.SecondsLeft() > MinLeftS)
        {
            s.Spots.AddRange(s.Spares);
            _tally.Grow(s.Spares.Count);
            _d.Row(new Dictionary<string, object?> { ["event"] = "spares", ["n"] = s.Spares.Count, ["left_s"] = Math.Round(_d.SecondsLeft()) });
            return true;
        }
        if (NoSpareEnd(s)) return false;   // NoSpare.cs: the next map, or every spot landed at call
        if (DeadLaps(s)) return DeadFill(s);   // Preview.cs: laps that cannot count end, the previews first
        if (s.FillLaps > 0 && _tally.Lap >= s.FillLaps) return false;
        var passed = Passed(s);
        var lap = _tally.Paired(SwitchLap(s, Enumerable.Range(0, s.Spots.Count).Where(i => passed.Count == 0 || passed.Contains(s.Spots[i].Label)).ToList()));   // WrongCall.cs, TechSwitch.cs: the pair stays together
        _tally.QueueLap(lap, Server.CurrentTime);
        _d.Row(new Dictionary<string, object?> { ["event"] = "lap", ["n"] = lap.Count, ["lap"] = _tally.Lap });
        _d.Trace($"spots done: blind lap {_tally.Lap} of {lap.Count}");
        return true;
    }

    /// <summary>The labels passed this session (its rows in results.jsonl).</summary>
    HashSet<string> Passed(Session s)
    {
        var out_ = new HashSet<string>();
        try
        {
            foreach (var ln in File.ReadLines(Path.Combine(_d.Dir, "results.jsonl")))
            {
                try
                {
                    using var doc = JsonDocument.Parse(ln);
                    var r = doc.RootElement;
                    if (r.ValueKind == JsonValueKind.Object && r.TryGetProperty("session", out var id) && id.GetString() == s.Id
                        && r.TryGetProperty("passed", out var p) && p.ValueKind == JsonValueKind.True
                        && r.TryGetProperty("label", out var l) && l.GetString() is { } lb) out_.Add(lb);
                }
                catch (JsonException) { }
            }
        }
        catch (IOException) { }
        return out_;
    }

    /// <summary>A hot reload or a resume of a session whose spares were in: its spots again.</summary>
    void SyncSpares()
    {
        if (_tally is { SparesIn: > 0 } t && _d.Session is { } s && s.Spots.Count < t.Spots)
            s.Spots.AddRange(s.Spares.Concat(s.Previews).Take(t.Spots - s.Spots.Count));
    }
}
