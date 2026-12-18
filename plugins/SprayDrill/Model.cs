// The spray drill without the game: session file, spot rotation, HUD text.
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
}

/// <summary>Full sprays per spot and over the session; which spot comes next.</summary>
public sealed class Tally
{
    readonly int _spots, _perSpot;
    readonly List<int> _scores = new();
    int _here;
    public int Current { get; private set; }
    public int Sprays => _scores.Count;

    public Tally(int spots, int perSpot)
    {
        _spots = Math.Max(1, spots);
        _perSpot = Math.Max(1, perSpot);
    }

    /// <summary>One full spray scored. True when the spot is done and the next one is up.</summary>
    public bool Record(int of10)
    {
        _scores.Add(of10);
        if (++_here < _perSpot) return false;
        Skip();
        return true;
    }

    public void Skip()
    {
        _here = 0;
        Current = (Current + 1) % _spots;
    }

    /// <summary>Every spot sprayed `laps` times over, but the `blind` ones skipped (no sight to him).</summary>
    public bool Done(int laps, int blind = 0) => laps > 0 && Sprays >= laps * Math.Max(1, _spots - blind) * _perSpot;

    /// <summary>Kept across a hot reload (DrillCore Keep.cs).</summary>
    public sealed record Saved(List<int> Scores, int Here, int Current);
    public Saved Save() => new(_scores.ToList(), _here, Current);
    public void Load(Saved k)
    {
        _scores.AddRange(k.Scores);
        _here = Math.Clamp(k.Here, 0, _perSpot - 1);
        Current = Math.Clamp(k.Current, 0, _spots - 1);
    }

    public double? Median => _scores.Count == 0 ? null : _scores.OrderBy(x => x).ElementAt(_scores.Count / 2);

    public string Line(Spot s) => $"Spot {Current + 1}/{_spots}: {s.Label}  ({s.Dist:0} units, {s.Weapon[7..]})  spray {_here + 1}/{_perSpot}";

    public string Footer(double secondsLeft) =>
        $"median {(Median is { } m ? $"{m:0}/10" : "-")} over {Sprays} sprays · {DrillKit.Clock(secondsLeft)} left";
}
