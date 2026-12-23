// The test laps (idea 1797519772-5): the weighted rotation draws his weak spots most, so almost
// every 5-rep block held one and 0 of 32 blocks were clean (review 1797519772). So the session
// trains by weight for its first test_after_s (11 min of the coach's active clock), then plays up
// to test_laps (3) laps back to back, each run_len DIFFERENT spots drawn evenly, the un-retired ones
// first (a retired one only to fill up), then trains by weight again. Only a lap with every rep
// clean counts for the gate (coach.xhairscore). Rows of a lap carry "test" (its number),
// "test_rep" and "test_len"; the HUD says TEST. F7 in a lap skips the spot: the lap can't be clean.
namespace XhairReplay;

public sealed class TestLaps
{
    readonly int _len, _max;
    readonly double _after;
    readonly Func<double> _elapsed;
    readonly Random _rng;
    List<int> _queue = new();       // this lap's spots still to play, the current one first
    List<int> _drawn = new();       // all the lap's spots, played or not (a skipped one's stand-in is none of them)
    List<bool> _done = new();       // per finished lap: clean
    bool _clean = true;             // the lap under way, so far
    /// <summary>The lap under way, 1-based; 0: training by weight.</summary>
    public int Lap { get; private set; }
    /// <summary>The lap's reps (run_len, or every spot when there are fewer).</summary>
    public int Len { get; private set; }
    public int Rep => Len - _queue.Count + 1;
    public int Finished => _done.Count;
    public int CleanLaps => _done.Count(c => c);
    /// <summary>No lap under way, or one only drawn (none of it played yet).</summary>
    public bool Between => Lap == 0 || Rep == 1;

    public TestLaps(int len, double afterS, int max, Func<double> elapsed, Random rng)
    {
        _len = Math.Max(1, len);
        _after = afterS;
        _max = max;
        _elapsed = elapsed;
        _rng = rng;
    }

    /// <summary>The spot to play in a lap (starting one once training is over), or null: train.</summary>
    /// <param name="skipMe">the self-test's spot to !skip, the lap's last: a random draw left it out 1 time in 6; the spot
    /// it takes the place of comes after the skip (Swap)</param>
    public int? Pick(int spots, Func<int, bool> retired, int current, Func<int, bool> gone, int skipMe = -1)
    {
        if (Lap == 0)
        {
            if (Finished >= _max || _elapsed() < _after) return null;
            List<int> Shuffled(bool r) => Enumerable.Range(0, spots).Where(i => retired(i) == r && !gone(i)).OrderBy(_ => _rng.Next()).ToList();
            _queue = Shuffled(false).Concat(Shuffled(true)).Take(_len).ToList();
            if (skipMe >= 0 && !gone(skipMe) && _queue.Count > 1)
            {
                if (!_queue.Remove(skipMe)) _queue.RemoveAt(_queue.Count - 1);
                _queue.Add(skipMe);
            }
            if (_queue.Count > 1 && _queue[0] == current) (_queue[0], _queue[1]) = (_queue[1], _queue[0]);
            _drawn = _queue.ToList();
            Lap = Finished + 1;
            Len = _queue.Count;
            _clean = true;
        }
        return _queue[0];
    }

    /// <summary>The lap's spot is played (or skipped: not clean); the last one ends the lap.</summary>
    public void Played(bool clean)
    {
        if (Lap == 0) return;
        _clean &= clean;
        _queue.RemoveAt(0);
        if (_queue.Count > 0) return;
        _done.Add(_clean);
        Lap = 0;
    }

    /// <summary>The lap's spot is gone for good (!skip): one not in this lap yet takes its place, so the lap keeps its
    /// length and can still be clean; with none left it goes as F7.</summary>
    public void Swap(int spots, Func<int, bool> retired, Func<int, bool> gone)
    {
        if (Lap == 0) return;
        var other = Enumerable.Range(0, spots).Where(i => !gone(i) && !_drawn.Contains(i)).OrderBy(retired).ThenBy(_ => _rng.Next()).ToList();
        if (other.Count == 0)
        {
            Played(false);
            return;
        }
        _queue[0] = other[0];
        _drawn.Add(other[0]);
    }

    /// <summary>The rep row's fields in a lap.</summary>
    public Dictionary<string, object?> Row() => Lap == 0 ? new()
        : new() { ["test"] = Lap, ["test_rep"] = Rep, ["test_len"] = Len };

    /// <summary>The HUD's line over the spot: "TEST 2/3 · spot 4 of 5".</summary>
    public string Head() => Lap == 0 ? "" : $"TEST {Lap}/{_max} · spot {Rep} of {Len}\n";

    /// <summary>The footer's part: the time to the first lap, else the clean laps.</summary>
    public string Foot() => Finished == 0 && Lap == 0 && _max > 0
        ? $"TEST in {DrillCore.DrillKit.Clock(_after - _elapsed())}"
        : $"clean test laps {CleanLaps}/{Finished}";

    /// <summary>Kept across a hot reload, with the tally.</summary>
    public sealed record Saved(int Lap, int Len, List<int> Queue, List<bool> Done, bool Clean, List<int>? Drawn = null);
    public Saved Save() => new(Lap, Len, _queue.ToList(), _done.ToList(), _clean, _drawn.ToList());
    public void Load(Saved? k, int spots)
    {
        if (k == null || k.Queue.Any(i => i < 0 || i >= spots)) return;
        (Lap, Len, _queue, _done, _clean) = (k.Queue.Count > 0 ? k.Lap : 0, k.Len, k.Queue, k.Done, k.Clean);
        _drawn = k.Drawn ?? k.Queue.ToList();  // a build before !skip: what is left to play
    }
}
