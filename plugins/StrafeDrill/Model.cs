// The strafe drill without the game: session file, which spot comes next, how hard the bot is, HUD text.
using System.Text.Json.Serialization;
using DrillCore;

namespace StrafeDrill;

/// <summary>One duel spot (written by coach.strafedrill).</summary>
public sealed partial class Spot
{
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    /// <summary>Me: my gun, where I stood at contact, facing him.</summary>
    [JsonPropertyName("me")] public Side Me { get; set; } = new();
    /// <summary>The killer: his gun, where he stood at contact, how he looked.</summary>
    [JsonPropertyName("killer")] public Side Killer { get; set; } = new();
    [JsonPropertyName("dist")] public float Dist { get; set; }
    /// <summary>Speed above which my first shot is a moving shot (units/s, for my gun).</summary>
    [JsonPropertyName("limit")] public float Limit { get; set; } = 78f;
    [JsonPropertyName("react_s")] public float ReactS { get; set; } = 0.3f;
    /// <summary>The killer's path in from the demo: [t, x, y, z, yaw, pitch], t from 0, ending
    /// where he stood at contact. The bot walks it; empty: he stands there at once.</summary>
    [JsonPropertyName("killer_frames")] public List<float[]> KillerFrames { get; set; } = new();

    /// <summary>A spot seeded from his DM moving shots (coach.strafeseed): his place there. Its
    /// killer has no place until StrafeDrill.Seed.cs traces one along his view.</summary>
    [JsonPropertyName("seed")] public float[]? Seed { get; set; }
    /// <summary>Its weight until he wins it clean (a seed: 3, so it comes up first), then 1.</summary>
    [JsonPropertyName("weight")] public float Start { get; set; } = 1f;

    /// <summary>One of his open peeks spots (coach.strafepeek): its peeks label, and a stop there counts as a
    /// counter-strafe only within PeekCounterS of letting go (StrafeDrill.Peek.cs).</summary>
    [JsonPropertyName("peek")] public string? Peek { get; set; }
    [JsonPropertyName("counter_only")] public bool CounterOnly { get; set; }

    public float Walk => KillerFrames.Count > 1 ? KillerFrames[^1][0] : 0f;

    static readonly string[] Pistols = { "glock", "usp_silencer", "hkp2000", "p250", "fiveseven", "tec9", "cz75a", "deagle", "elite", "revolver" };

    /// <summary>A pistol under 300 units: he rushes the shot here (pick 1797508443-6).</summary>
    public bool ClosePistol => Dist < 300 && Pistols.Contains(Me.Weapon.Replace("weapon_", ""));
}

public sealed partial class Session : DrillSession
{
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
    /// <summary>Rounds over all spots before the session is complete; 0: until the time is up.</summary>
    [JsonPropertyName("laps")] public int Laps { get; set; }
    [JsonPropertyName("w_block")] public bool WBlock { get; set; }  // a W block in the second half (his A-D gate passed)
}

/// <summary>How a rep went, for the tally. Bad: a timeout_alive, loss, moving or parked rep (a timeout_unseen is not: Unseen).
/// Clean: a win under 0.5 s whose first hit was on the head, not from standing still (still, or a release at 0 u/s). Again: the same spot once more (a close pistol fail;
/// a moving one adds to the Streak).
/// Release: stopped by letting go of the key, not moving at the shot (the gate: at most 20 %).
/// Forward: a W rep (W/S keys, StrafeDrill.Forward.cs); its counters are kept apart too.</summary>
public readonly record struct Outcome(bool? Moving, bool Counter, bool Parked, bool Won, bool Bad, bool Clean, bool Again,
    bool Release = false, bool Forward = false, bool Unseen = false, bool Blocked = false);

/// <summary>Reps, moving, counter-strafed (A/D and W/S apart too) and released first shots; which spot comes next, by weight;
/// how hard the bot is this lap.</summary>
public sealed partial class Tally
{
    const float ReactFloor = 0.18f, Harder = 0.8f;
    readonly int _spots;
    readonly Random _rng;
    readonly float[] _start;  // each spot's weight until a clean win there (Spot.Start)
    HashSet<int> _cleaned = new(), _dropped = new();  // ...won clean; skipped for good (a seed with no place, a spot unseen twice)
    int[] _unseen;  // each spot's timeout_unseen reps in a row (StrafeDrill.Unseen.cs)
    int _shots, _moving, _counter, _release, _lapReps, _lapWins, _shotsW, _counterW;  // ...W: of the W reps
    bool _again;
    List<int[]> _recent = new();  // the last two laps: [spot, bad, clean]
    public int Current { get; private set; }
    /// <summary>The spots drawn now (null: all): the W block's far ones (StrafeDrill.Forward.cs).</summary>
    public bool[]? Only { get; set; }
    public int Reps { get; private set; }
    /// <summary>Moving fails in a row at this close pistol spot (it repeats them): 2 or more breaks the streak (StrafeDrill.Streak.cs).</summary>
    public int Streak { get; private set; }
    /// <summary>The bot's reaction time is the killer's times this (floor 0.18 s).</summary>
    public float ReactScale { get; private set; } = 1f;

    public Tally(int spots, Random? rng = null, float[]? start = null)
    {
        _spots = Math.Max(1, spots);
        _start = start ?? new float[0];
        _rng = rng ?? new Random();
        _unseen = new int[_spots];
        Current = _rng.Next(_spots);
    }

    public float React(Spot s) => ReactMore + (ReactScale >= 1f ? s.ReactS : Math.Min(s.ReactS, Math.Max(ReactFloor, s.ReactS * ReactScale)));  // ReactMore: StrafeDrill.Wide.cs

    /// <summary>He fights this long after he appeared, seen or not: shorter once the bot is harder.</summary>
    public float ShowFightS => ReactScale < 1f ? 1.0f : 1.5f;

    /// <summary>Base 1 (a seed's start weight until he wins it clean), +2 per bad rep at the spot in the last two laps,
    /// -0.5 per clean win, at least 0.25; 0 once dropped.</summary>
    public float Weight(int spot) => _dropped.Contains(spot) ? 0f : Math.Max(0.25f,
        Base(spot) + _recent.Where(r => r[0] == spot).Sum(r => 2f * r[1] - 0.5f * r[2]));

    float Base(int spot) => spot < _start.Length && !_cleaned.Contains(spot) && _start[spot] > 0 ? _start[spot] : 1f;

    /// <summary>The current spot never again this session (a seed with no place for the bot);
    /// false when no other spot is left.</summary>
    public bool Drop()
    {
        if (!_dropped.Contains(Current) && _dropped.Count + 1 >= _spots) return false;
        _dropped.Add(Current);
        Skip();
        return true;
    }

    /// <summary>!skip (StrafeDrill.Skip.cs): spot i never again this session; false when no other is left.</summary>
    public bool Remove(int i)
    {
        if (i < 0 || i >= _spots || (!Gone(i) && _dropped.Count + 1 >= _spots)) return false;
        _dropped.Add(i);
        return true;
    }

    public bool Gone(int i) => _dropped.Contains(i);

    public void Record(Outcome o)
    {
        Reps++;
        if (o.Moving != null || o.Parked)
        {
            _shots++;
            if (o.Moving == true) _moving++;
            if (o.Counter) _counter++;
            Cues(o.Counter);  // the tick (StrafeDrill.Cue.cs)
            if (o.Release) _release++;
            if (o.Forward) (_shotsW, _counterW) = (_shotsW + 1, _counterW + (o.Counter ? 1 : 0));
        }
        _recent.Add(new[] { Current, o.Bad ? 1 : 0, o.Clean ? 1 : 0 });
        if (o.Clean) _cleaned.Add(Current);
        Unseen(o.Unseen, o.Parked);
        if (_recent.Count > 2 * _spots) _recent.RemoveAt(0);
        if (!o.Blocked) _lapReps++;  // a blocked rep is no duel (StrafeDrill.Blocked.cs)
        if (o.Won) _lapWins++;
        if (_lapReps >= _spots)  // a lap: 90 % won makes him faster, under 70 % back to the killer's own
        {
            var pct = (float)_lapWins / _lapReps;
            if (pct >= 0.9f) ReactScale *= Harder;
            else if (pct < 0.7f) ReactScale = 1f;
            _lapReps = _lapWins = 0;
        }
        _again = o.Again;
        Streak = o.Moving == true && o.Again ? Streak + 1 : 0;
        Next();
    }

    /// <summary>The self-test plays this spot next.</summary>
    public void Go(int spot) => Current = Math.Clamp(spot, 0, _spots - 1);

    public void Skip()
    {
        _again = false;
        Streak = 0;
        Next();
    }

    /// <summary>The next spot: the same once more after a close pistol fail, else drawn by
    /// weight, never the one just played (no fixed order to learn).</summary>
    void Next()
    {
        if (_again || _spots == 1) return;
        var w = Enumerable.Range(0, _spots).Select(i => i == Current || Only?[i] == false ? 0f : Weight(i)).ToArray();
        var x = (float)_rng.NextDouble() * w.Sum();
        for (var i = 0; i < _spots; i++)
        {
            if ((x -= w[i]) < 0 && w[i] > 0)
            {
                Current = i;
                return;
            }
        }
        if (Array.FindLastIndex(w, v => v > 0) is var last and >= 0) Current = last;  // else every other spot is dropped: this one again
    }

    /// <summary>Kept across a hot reload (DrillCore Keep.cs).</summary>
    public sealed record Saved(int Shots, int Moving, int Current, int Reps, int Counter = 0, float ReactScale = 1f,
        int LapReps = 0, int LapWins = 0, bool Again = false, List<int[]>? Recent = null, int Release = 0, int Streak = 0, TapBefore? Before = null,  // Before: StrafeDrill.Opening.cs
        int ShotsW = 0, int CounterW = 0, List<int>? Cleaned = null, List<int>? Dropped = null, List<bool>? Last = null, List<int>? Unseen = null, int TowardWait = 0, int Early = 0, int TapReps = 0,
        int Click = 0, int Fasts = 0, List<bool>? ClickLast = null,  // StrafeDrill.Level.cs
        List<bool>? TapLast = null, string? TapEnd = null, bool TapRetried = false,
        TapBlocks? TapBack = null,  // StrafeDrill.TapBack.cs
        List<int?>? RhythmLast = null);  // StrafeDrill.Rhythm.cs
    public Saved Save() => new(_shots, _moving, Current, Reps, _counter, ReactScale, _lapReps, _lapWins, _again, _recent, _release, Streak, Before,
        _shotsW, _counterW, _cleaned.ToList(), _dropped.ToList(), _last.ToList(), _unseen.ToList(), TowardWait, Early, TapReps,
        Click, Fasts, _clickLast.ToList(), _tapLast.ToList(), TapEnd, TapRetried, TapBack, _rhythmLast.ToList());
    public void Load(Saved k)
    {
        (_shots, _moving, Current, Reps) = (k.Shots, k.Moving, Math.Clamp(k.Current, 0, _spots - 1), k.Reps);
        (_counter, ReactScale, _lapReps, _lapWins, _again) = (k.Counter, k.ReactScale, k.LapReps, k.LapWins, k.Again);
        (_release, Streak, _shotsW, _counterW) = (k.Release, k.Again ? k.Streak : 0, k.ShotsW, k.CounterW);
        _recent = (k.Recent ?? new()).Where(r => r is { Length: 3 } && r[0] < _spots).ToList();
        (_cleaned, _dropped) = ((k.Cleaned ?? new()).ToHashSet(), (k.Dropped ?? new()).Where(i => i < _spots).ToHashSet());
        _last = k.Last ?? new();
        TapLoad(k, StrafeDrill.TapWindow);  // StrafeDrill.Taps.cs
        ClickLoad(k);  // StrafeDrill.Level.cs
        _rhythmLast = k.RhythmLast?.ToList() ?? new();  // StrafeDrill.Rhythm.cs
        (TowardWait, Early) = (k.TowardWait, k.Early);
        _unseen = Enumerable.Range(0, _spots).Select(i => k.Unseen?.ElementAtOrDefault(i) ?? 0).ToArray();
    }

    /// <summary>The spots not dropped: a lap's length.</summary>
    public int Playable => _spots - _dropped.Count;

    public bool Done(int laps) => laps > 0 && Reps >= laps * Playable;

    public string Footer(double secondsLeft) =>
        $"counter-strafed {Pct(_counter)} (A/D {Pct(_counter - _counterW, _shots - _shotsW)}, W/S {Pct(_counterW, _shotsW)})" +
        $" · moving {Pct(_moving)} · released {Pct(_release)} of {_shots} · {DrillKit.Clock(secondsLeft)} left";

    public string CounterPct => Pct(_counter);  // the session's end sentence (StrafeDrill.Big.cs)
    string Pct(int n) => Pct(n, _shots);
    static string Pct(int n, int of) => of > 0 ? $"{100 * n / of}%" : "-";
}
