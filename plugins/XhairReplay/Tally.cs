// The xhair drill's spot rotation and session counts (split from Model.cs for the size limit).
using DrillCore;

namespace XhairReplay;

/// <summary>Reps over the session; which spot comes next, by weakness, or in a test lap evenly.</summary>
public sealed class Tally
{
    const int Window = 10, RetireWins = 5;
    const float Floor = 0.1f;
    readonly IReadOnlyList<Spot> _s;
    readonly Random _rng;
    readonly List<bool> _clean = new();
    readonly List<float> _deg = new();
    List<List<bool>> _recent;      // per spot: won, the last Window reps (before, then now)
    List<int> _streak;             // per spot: wins in a row with the height kept, this session
    List<List<float>> _height;     // per spot: height_off this session (+ too high)
    public int Current { get; private set; }
    public TestLaps Test { get; }
    /// <summary>Which reps show the head-height line (Hint.cs, idea 1797519772-7).</summary>
    public Hints Hint { get; }
    /// <summary>Which spots get a placement rep (Place.cs, idea 1797606364-2).</summary>
    public Places Place { get; }

    /// <param name="elapsed">the session's active seconds so far (the test laps start after testAfterS)</param>
    public Tally(IReadOnlyList<Spot> spots, int runLen, int startSpot = 0, Random? rng = null,
        Func<double>? elapsed = null, double testAfterS = 660, int testLaps = 3)
    {
        _s = spots.Count > 0 ? spots : new[] { new Spot() };
        _rng = rng ?? new Random();
        _skipMe = _s.ToList().FindIndex(x => Drill<Session>.IsSkipMe(x.Label));
        Test = new TestLaps(runLen, testAfterS, testLaps, elapsed ?? (() => 0), _rng);
        _recent = _s.Select(s => s.Recent.TakeLast(Window).ToList()).ToList();
        Hint = new Hints(_recent);
        Place = new Places(_s.Select(s => s.Place));
        _streak = _s.Select(_ => 0).ToList();
        _height = _s.Select(_ => new List<float>()).ToList();
        Current = startSpot >= 1 && startSpot <= _s.Count ? startSpot - 1 : -1;
        if (Current < 0) Next();
    }

    int Spots => _s.Count;
    public int Reps => _clean.Count;
    public float? Median => _deg.Count == 0 ? null : _deg.OrderBy(d => d).ElementAt(_deg.Count / 2);

    /// <summary>This rep shows the head-height line: its spot has hinted reps left, and it is no test lap's.</summary>
    public bool Hinted => Test.Lap == 0 && Hint.Left(Current) > 0;

    /// <summary>This rep is a place rep: its spot is stuck, and it is no test lap's.</summary>
    public bool Placing => Test.Lap == 0 && Place.On(Current);

    public bool Retired(int i) => _s[i].Retired || _streak[i] >= RetireWins;

    /// <summary>1 minus his win rate over the spot's last 10 reps (at least 0.1); 0 once retired.</summary>
    public float Weight(int i) => Retired(i) || _gone.Contains(i) ? 0f
        : _recent[i].Count == 0 ? 1f : Math.Max(Floor, 1f - (float)_recent[i].Count(w => w) / _recent[i].Count);

    /// <param name="deg">degrees off at first sight; null: not measured (or seen at the start)</param>
    /// <param name="height">crosshair height when judged; null: not judged</param>
    /// <param name="hinted">the rep showed the head-height line</param>
    public void Record(bool won, bool clean, bool heightKept, float? deg, float? height, bool hinted = false)
    {
        _clean.Add(clean);
        if (deg is { } d) _deg.Add(d);
        var r = _recent[Current];
        r.Add(won);
        if (r.Count > Window) r.RemoveAt(0);
        Hint.Played(Current, r, hinted);
        _streak[Current] = won && heightKept ? _streak[Current] + 1 : 0;
        if (height is { } h) _height[Current].Add(h);
        Test.Played(clean);
        Next();
    }

    readonly HashSet<int> _gone = new();
    readonly int _skipMe;  // the self-test's spot to !skip (DrillCore Skip.cs), -1: none

    /// <summary>!skip (XhairReplay.Skip.cs): spot i never comes again this session, a test lap draws another in its
    /// place; on to the next if it is the one he is on. False when no other spot is left.</summary>
    public bool Remove(int i)
    {
        if (i < 0 || i >= Spots || (!_gone.Contains(i) && _gone.Count + 1 >= Spots)) return false;
        _gone.Add(i);
        if (i != Current) return true;
        Test.Swap(Spots, Retired, _gone.Contains);
        Next();
        return true;
    }

    public void Skip()
    {
        Test.Played(false);
        Next();
    }

    /// <summary>The next spot: a test lap's, else drawn by weight, never the one just played; when
    /// every other spot is retired, any of them.</summary>
    void Next()
    {
        if (Test.Pick(Spots, Retired, Current, _gone.Contains, _skipMe) is { } t)
        {
            Current = t;
            return;
        }
        if (Spots - _gone.Count == 1)
        {
            Current = Enumerable.Range(0, Spots).First(i => !_gone.Contains(i));
            return;
        }
        var w = Enumerable.Range(0, Spots).Select(i => i == Current ? 0f : Weight(i)).ToArray();
        if (w.Sum() <= 0) w = Enumerable.Range(0, Spots).Select(i => i == Current || _gone.Contains(i) ? 0f : 1f).ToArray();
        var x = (float)_rng.NextDouble() * w.Sum();
        for (var i = 0; i < Spots; i++)
        {
            if ((x -= w[i]) < 0 && w[i] > 0)
            {
                Current = i;
                return;
            }
        }
        Current = Array.FindLastIndex(w, v => v > 0);
    }

    /// <summary>Where his crosshair sits on average at spot i, as a hint: "avg 7u LOW, raise it".</summary>
    public string Bias(int i)
    {
        if (_height[i].Count == 0) return "";
        var m = _height[i].Average();
        return Math.Abs(m) < 3f ? $"this spot: avg {Math.Abs(m):0}u, on his head"
            : $"this spot: avg {Math.Abs(m):0}u {(m < 0 ? "LOW, raise it" : "HIGH, lower it")}";
    }

    /// <summary>Kept across a hot reload (DrillCore Keep.cs).</summary>
    public sealed record Saved(List<bool> Clean, List<float> Deg, int Current, List<List<bool>>? Recent = null,
        List<int>? Streak = null, List<List<float>>? Height = null, TestLaps.Saved? Laps = null, List<int>? Hints = null,
        List<PlaceState>? Placed = null);
    public Saved Save() => new(_clean.ToList(), _deg.ToList(), Current, _recent, _streak, _height, Test.Save(), Hint.Save(), Place.Save());
    public void Load(Saved k)
    {
        _clean.AddRange(k.Clean);
        _deg.AddRange(k.Deg);
        Current = Math.Clamp(k.Current, 0, Spots - 1);
        if (k.Recent?.Count == Spots) _recent = k.Recent;
        if (k.Streak?.Count == Spots) _streak = k.Streak;
        if (k.Height?.Count == Spots) _height = k.Height;
        Test.Load(k.Laps, Spots);
        Hint.Load(k.Hints);
        Place.Load(k.Placed);
    }

    /// <summary>Done after `laps` rounds over the spots (0: never, the time ends it), never inside a test lap.</summary>
    public bool Done(int laps) => laps > 0 && Reps >= laps * (Spots - _gone.Count) && Test.Between;

    public string Line(Spot s, string? bias = null) => Test.Head() + $"Spot {Current + 1}/{Spots}: {s.Label}  (in the match: {s.MatchDeg:0}° off" +
        (s.Angle ? ", turn to him first)" : ")") + ((bias ?? Bias(Current)) is { Length: > 0 } b ? $"\n{b}" : "");

    public string Footer(double secondsLeft) =>
        $"median {(Median is { } m ? $"{m:0.0}°" : "-")} · {Test.Foot()} · {DrillKit.Clock(secondsLeft)} left";
}
