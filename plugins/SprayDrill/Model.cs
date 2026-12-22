// The spray drill without the game: session file, spot rotation, HUD text.
using System.Text.Json;
using System.Text.Json.Serialization;
using DrillCore;

namespace SprayDrill;

/// <summary>One duel spot (written by coach.spraydrill).</summary>
public sealed class Spot
{
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    /// <summary>Me: where I stood at contact, facing him.</summary>
    [JsonPropertyName("me")] public Side Me { get; set; } = new();
    /// <summary>The killer: where he stood at contact.</summary>
    [JsonPropertyName("killer")] public Side Killer { get; set; } = new();
    [JsonPropertyName("dist")] public float Dist { get; set; }
    /// <summary>The gun I spray with here (weapon_ classname).</summary>
    [JsonPropertyName("weapon")] public string Weapon { get; set; } = "weapon_ak47";
}

public sealed class Session : DrillSession
{
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
    [JsonPropertyName("laps")] public int Laps { get; set; }
    [JsonPropertyName("per_spot")] public int PerSpot { get; set; } = 3;
    /// <summary>The sprays a session needs to verify (drills.json min_shots; idea 1797521996-3).</summary>
    [JsonPropertyName("need")] public int Need { get; set; }
    [JsonPropertyName("carry")] public Carry? Carry { get; set; }
}

/// <summary>Today's dropped sessions' whole sprays and where they stopped (coach.spraydrill.carry;
/// idea 1797521996-5): this session goes on from them.</summary>
public sealed class Carry
{
    [JsonPropertyName("from")] public List<string> From { get; set; } = new();
    [JsonPropertyName("spot")] public int Spot { get; set; } = 1;
    [JsonPropertyName("here")] public int Here { get; set; }
    [JsonPropertyName("reps")] public List<JsonElement> Reps { get; set; } = new();

    public IEnumerable<int> Scores() =>
        Reps.Select(r => r.ValueKind == JsonValueKind.Object && r.TryGetProperty("hits_first10", out var f) && f.TryGetInt32(out var n) ? n : 0);
}

/// <summary>Full sprays per spot and over the session; which spot comes next.</summary>
public sealed class Tally
{
    readonly int _spots, _perSpot, _need;
    readonly List<int> _scores = new();
    int _here;
    public int Current { get; private set; }
    public int Sprays => _scores.Count;
    /// <summary>Of them, carried in from today's dropped sessions.</summary>
    public int Carried { get; private set; }

    public Tally(int spots, int perSpot, int need = 0)
    {
        _spots = Math.Max(1, spots);
        _perSpot = Math.Max(1, perSpot);
        _need = need;
    }

    /// <summary>A whole-magazine spray's scores on its row: "hits_first10", the gate's (his hits among
    /// the first 10 bullets, where a duel is won; idea 1797521996-2), and "hits_of_10", the whole
    /// magazine scaled to 10 (the control). Returns the first.</summary>
    public static int Score(Dictionary<string, object?> row, List<bool> hits, int mag)
    {
        var first = hits.Take(10).Count(h => h);
        row["hits_first10"] = first;
        row["hits_of_10"] = (int)Math.Round(hits.Count(h => h) * 10.0 / Math.Max(1, mag), MidpointRounding.ToEven);
        return first;
    }

    /// <summary>One full spray scored (its first 10 bullets). True when the spot is done and the next one is up.</summary>
    public bool Record(int of10)
    {
        _scores.Add(of10);
        if (++_here < _perSpot) return false;
        Skip();
        return true;
    }

    readonly HashSet<int> _gone = new();  // !skip (DrillCore Skip.cs)
    public bool Gone(int i) => _gone.Contains(i);

    /// <summary>!skip: spot i never again this session; false when no other is left.</summary>
    public bool Remove(int i)
    {
        if (i < 0 || i >= _spots || (!_gone.Contains(i) && _gone.Count + 1 >= _spots)) return false;
        _gone.Add(i);
        return true;
    }

    public void Skip()
    {
        _here = 0;
        do Current = (Current + 1) % _spots; while (_gone.Contains(Current));
    }

    /// <summary>Every spot sprayed `laps` times over (this session's sprays), but the `blind` ones skipped (no sight to him).</summary>
    public bool Done(int laps, int blind = 0) => laps > 0 && Sprays - Carried >= laps * Math.Max(1, _spots - blind - _gone.Count) * _perSpot;

    /// <summary>Kept across a hot reload (DrillCore Keep.cs).</summary>
    public sealed record Saved(List<int> Scores, int Here, int Current, int Carried = 0);
    public Saved Save() => new(_scores.ToList(), _here, Current, Carried);
    public void Load(Saved k)
    {
        _scores.AddRange(k.Scores);
        _here = Math.Clamp(k.Here, 0, _perSpot - 1);
        Current = Math.Clamp(k.Current, 0, _spots - 1);
        Carried = Math.Clamp(k.Carried, 0, _scores.Count);
    }

    /// <summary>Goes on from today's dropped sessions: their sprays, at their spot (1-based), `here` sprays done there.</summary>
    public void Carry(IEnumerable<int> scores, int spot, int here)
    {
        _scores.AddRange(scores);
        Carried = _scores.Count;
        Current = Math.Clamp(spot - 1, 0, _spots - 1);
        _here = Math.Max(0, here);
        if (_here >= _perSpot) Skip();
    }

    /// <summary>Until his first spray here: "last time: 1 scored spray, finish 19 more".</summary>
    public string Resumed() => Carried == 0 || Sprays > Carried ? ""
        : $"last time: {Carried} scored spray{(Carried == 1 ? "" : "s")}{(_need > Carried ? $", finish {_need - Carried} more" : ": the sprays are in")}\n";

    public double? Median => _scores.Count == 0 ? null : _scores.OrderBy(x => x).ElementAt(_scores.Count / 2);

    public string Line(Spot s) => $"Spot {Current + 1}/{_spots}: {s.Label}  ({s.Dist:0} units, {s.Weapon[7..]})  spray {_here + 1}/{_perSpot}";

    /// <summary>"sprays 3/20": his whole sprays against the session's need, how far from a verified session.</summary>
    public string Footer(double secondsLeft) =>
        $"first 10 bullets: median {(Median is { } m ? $"{m:0}/10" : "-")} · sprays {Sprays}{(_need > 0 ? $"/{_need}" : "")} · {DrillKit.Clock(secondsLeft)} left";
}
