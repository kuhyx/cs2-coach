// The drill without the game: session file, spot rotation, HUD text (Side is DrillCore's,
// plugins/DrillCore/Game.cs). No CounterStrikeSharp types here, so this part is plain C#.
using System.Text.Json.Serialization;
using DrillCore;

namespace TradeDrill;

/// <summary>One trade chance of his matches (written by coach.tradedrill): a mate fell near
/// him; where the three of them stood at that moment.</summary>
public sealed partial class Spot
{
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    [JsonPropertyName("outcome")] public string Outcome { get; set; } = "missed";  // in the match
    [JsonPropertyName("me")] public Side Me { get; set; } = new();
    [JsonPropertyName("mate")] public Side Mate { get; set; } = new();
    [JsonPropertyName("killer")] public Side Killer { get; set; } = new();
    /// <summary>The killer stands still this long after the cue: then he fights (bot_stop 0).</summary>
    /// <summary>The match's kill of the mate was a headshot: so is the killfeed's (TradeDrill.Death.cs).</summary>
    [JsonPropertyName("headshot")] public bool Headshot { get; set; }
    [JsonPropertyName("react_s")] public float ReactS { get; set; } = 0.4f;
    /// <summary>His gun's accurate speed (coach.peekreplay.limit): a first shot faster is moving (TradeDrill.Stop.cs).</summary>
    [JsonPropertyName("limit")] public float Limit { get; set; }
    /// <summary>Its band of killer distance, 0 the nearest (coach.tradeband, Model.Band.cs).</summary>
    [JsonPropertyName("band")] public int Band { get; set; }

    /// <summary>The hint's HUD line, "killer: Long Doors, 1580 u, front-left": his place (if known), how far
    /// from where he stands, and which way from where he looks at the start.</summary>
    public string KillerLine(string place)
    {
        if (Me.Pos is not { Length: 3 } a || Killer.Pos is not { Length: 3 } b) return "";
        float dx = b[0] - a[0], dy = b[1] - a[1];
        var rel = MathF.Atan2(dy, dx) * 180f / MathF.PI - (Me.Ang is { Length: 2 } g ? g[1] : 0f);
        rel = ((rel % 360f) + 540f) % 360f - 180f;  // -180..180, + is to his left
        var (deg, side) = (MathF.Abs(rel), rel > 0 ? "left" : "right");
        var dir = deg <= 30 ? "front" : deg <= 75 ? $"front-{side}" : deg <= 105 ? side : deg <= 150 ? $"back-{side}" : "behind";
        var dist = MathF.Round(MathF.Sqrt(dx * dx + dy * dy) / 10f) * 10f;
        return "killer: " + (place != "" ? place + ", " : "") + $"{dist:0} u, {dir}";
    }
}

/// <summary>session.json: the common part (DrillCore.DrillSession) plus the spots and trades needed.</summary>
public sealed class Session : DrillSession
{
    [JsonPropertyName("wins_needed")] public int WinsNeeded { get; set; } = 2;
    /// <summary>After lap 1: full-speed trades in a row a spot needs; spots traded under lap_pct % go in (Model.Lap.cs).</summary>
    [JsonPropertyName("lap_wins")] public int LapWins { get; set; } = 2;
    [JsonPropertyName("lap_pct")] public int LapPct { get; set; } = 60;
    /// <summary>A spot's reps in a lap before it is parked till the next one (Model.Park.cs).</summary>
    [JsonPropertyName("park_reps")] public int ParkReps { get; set; } = 8;
    [JsonPropertyName("trade_s")] public float TradeS { get; set; } = 5f;
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
    /// <summary>The bands' names, "< 900 u" (coach.tradeband.LABELS); none: no band on the HUD.</summary>
    [JsonPropertyName("bands")] public List<string> Bands { get; set; } = new();
    /// <summary>The first spot, 1-based (0: the first): a session resumed after a crash today on this map starts at
    /// the crashed one's last spot (coach.history.resume), as PeekReplay does; the round robin goes on from there.</summary>
    [JsonPropertyName("start_spot")] public int StartSpot { get; set; }
}

/// <summary>Trades and tries per spot; which spot comes next; the HUD line. A miss (lost, missed_*)
/// brings its spot again at once, up to Block tries in a row (review 1797606066: in spot order a missed
/// spot came back about 140 s later; the peeks drill's blocks, PeekReplay Model.cs). Hints: where the killer
/// will be (review 1797606066, TradeDrill.Hint.cs). A ladder per spot (review 1797606066): Stage 0 the killer holds
/// SlowReactS after the cue, Top his spot's react_s (0.4 s); a trade goes up, Down non-trades in a row at a stage go
/// down. He stays at 1 HP on both (kuhy, 2026-12-17: "ALWAYS make me have LOWEST POSSIBLE HP"). Only Top trades
/// count toward clearing a spot. Spots near to far, a band at a time (Model.Band.cs). Laps of the weak spots until
/// the time is up (Model.Lap.cs). A spot not cleared in ParkReps reps of a lap waits for the next; one parked twice rests,
/// and a parked spot never fills a lap alone (Model.Park.cs).</summary>
public sealed partial class Progress
{
    public const int Block = 3;
    public const int HintReps = 2, HintRow = 2;
    public const float HintSawS = 1f;
    public const int Top = 1, Down = 3;
    public const float SlowReactS = 1f;
    readonly int _need;
    public readonly int[] Wins, Tries;
    public int Current { get; private set; }
    /// <summary>The current spot's try in a row (its block).</summary>
    public int Run { get; private set; } = 1;
    bool _again;
    /// <summary>Per spot: its hinted reps left, its non-trades in a row, the killer's place (TradeDrill.Hint.cs).</summary>
    public readonly int[] Hints, Row;
    public readonly string[] Places;
    /// <summary>Per spot: its stage, its non-trades in a row at it. Moved: the last rep's step (+1 up, -1 down).</summary>
    public readonly int[] Stage, Fails;
    public int Moved { get; private set; }

    public Progress(int spots, int winsNeeded, int[]? bands = null, string[]? names = null, int start = 0, int lapWins = 2,
        int lapPct = 60, int park = 8)
    {
        Current = Math.Clamp(start, 0, Math.Max(0, spots - 1));
        _need = Math.Max(1, winsNeeded);
        (_lapNeed, _lapPct) = (Math.Max(1, lapWins), lapPct);
        Traded = new int[spots];
        Streak = new int[spots];
        (CleanRun, Standing) = (new int[spots], new bool[spots]);
        In = Enumerable.Repeat(true, spots).ToArray();
        (LapReps, Parked, Back, _park) = (new int[spots], new bool[spots], new bool[spots], Math.Max(1, park));
        Wins = new int[spots];
        Kills = Enumerable.Range(0, spots).Select(_ => new List<float>()).ToArray();
        Tries = new int[spots];
        Hints = new int[spots];
        Row = new int[spots];
        Places = Enumerable.Repeat("", spots).ToArray();
        CueOffs = Enumerable.Repeat(-1f, 2 * spots).ToArray();
        Stage = new int[spots];
        Fails = new int[spots];
        Band = bands?.Length == spots ? bands : new int[spots];
        Names = names ?? Array.Empty<string>();
        Open = spots > 0 ? Band.Min() : 0;
        // a resumed crash (Session.StartSpot): his band then was open, else Next would leave it after one rep
        if (spots > 0) Open = Math.Max(Open, Band[Current]);
        Widen();
    }

    public int Count => Wins.Length;

    /// <summary>Kept across a hot reload (DrillCore Keep.cs); a build before blocks keeps none: run 1.</summary>
    public sealed record Saved(int[] Wins, int[] Tries, int Current, int Run = 1, int[]? Hints = null, int[]? Row = null,
        string[]? Places = null, int[]? Stage = null, int[]? Fails = null, int Open = 0, int Lap = 1, int[]? Traded = null,
        int[]? Streak = null, bool[]? In = null, int[]? SlowLap = null, int[]? LapReps = null, bool[]? Parked = null, bool[]? Back = null,
        int[]? CleanRun = null, bool[]? Standing = null, float[]? CueOffs = null,
        float[][]? Kills = null, float[]? Looks = null, WonState? Goal = null, int[][]? Parks = null, int[]? Resting = null,
        bool Filler = false);
    public Saved Save() => new(Wins.ToArray(), Tries.ToArray(), Current, Run, Hints.ToArray(), Row.ToArray(), Places.ToArray(),
        Stage.ToArray(), Fails.ToArray(), Open, Lap, Traded.ToArray(), Streak.ToArray(), In.ToArray(), SlowLap.ToArray(),
        LapReps.ToArray(), Parked.ToArray(), Back.ToArray(), CleanRun.ToArray(), Standing.ToArray(), CueOffs.ToArray(),
        Kills.Select(x => x.ToArray()).ToArray(), Looks: Looks.ToArray(), Goal: SaveWon(),
        Parks: _parks.Select(x => new[] { x.Key, x.Value }).ToArray(), Resting: _resting.ToArray(), Filler: Filler);
    public void Load(Saved k)
    {
        if (k.Wins.Length != Count || k.Tries.Length != Count) return;
        k.Wins.CopyTo(Wins, 0);
        k.Tries.CopyTo(Tries, 0);
        Current = Math.Clamp(k.Current, 0, Math.Max(0, Count - 1));
        Run = Math.Clamp(k.Run, 1, Block);
        if (k.Hints?.Length == Count) k.Hints.CopyTo(Hints, 0);
        if (k.Row?.Length == Count) k.Row.CopyTo(Row, 0);
        if (k.Places?.Length == Count) k.Places.CopyTo(Places, 0);
        if (k.Stage?.Length == Count) k.Stage.CopyTo(Stage, 0);
        if (k.Fails?.Length == Count) k.Fails.CopyTo(Fails, 0);
        Open = Math.Max(Open, k.Open);
        LoadLap(k);
        LoadPark(k);
        if (k.CueOffs?.Length == CueOffs.Length) k.CueOffs.CopyTo(CueOffs, 0);
        if (k.Looks?.Length == Looks.Length) k.Looks.CopyTo(Looks, 0);
        LoadMaster(k);
        LoadWon(k);
        Widen();
    }

    /// <summary>The current spot's rep is hinted: the killer's mark through its Wait.</summary>
    public bool Hinted => Count > 0 && Hints[Current] > 0;

    /// <summary>The current spot's stage and how long the killer holds after the cue on it.</summary>
    public int StageNow => Count > 0 ? Stage[Current] : Top;
    public float ReactS(float spotS) => StageNow < Top ? Math.Max(SlowReactS, spotS) : spotS;

    /// <summary>A rep's end: its result and when he first saw the killer (s after the cue, null never). A hinted
    /// rep uses one up. Seen in under HintSawS: no hints after it (he knows where); else a missed_unseen or
    /// missed_noshot, or HintRow non-trades in a row, bring HintReps hinted reps of the spot. A trade at killS past the
    /// spot's tighter window is slow: still a trade, the spot again once a lap (Model.Master.cs).</summary>
    public void Record(bool won, string result = "", float? sawS = null, float? cueOff = null,
        float? killS = null, float? window = null)
    {
        var i = Current;
        Tries[i]++;
        if (won && Stage[i] == Top) Wins[i]++;
        Master(i, won, killS, window);
        FullRep(i);
        Tally(i, won);
        Park(i);
        NoteCue(i, cueOff);
        Moved = won ? (Stage[i] < Top ? 1 : 0) : ++Fails[i] >= Down && Stage[i] > 0 ? -1 : 0;
        if (won || Moved != 0) (Stage[i], Fails[i]) = (Stage[i] + Moved, 0);
        _again = !won || SlowAgain(i);
        if (Hints[i] > 0) Hints[i]--;
        Row[i] = won ? 0 : Row[i] + 1;
        if (sawS < HintSawS) Hints[i] = 0;
        else if (result is "missed_unseen" or "missed_noshot" or "no_swing" or "blind_fire" || Row[i] >= HintRow) Hints[i] = HintReps;
        Widened();
    }

    /// <summary>After a miss (or a lap's first slow kill there), the same spot again until its Block-th try in a row (not on a skip, F7). Else round
    /// robin over the spots not cleared yet (in this lap) nor parked in the open bands, after the current one. False when all are done.</summary>
    public bool Next(bool skip = false)
    {
        var again = _again && !skip && Run < Block && !Done(Current);
        (_again, Filler) = (false, false);
        if (again)
        {
            Run++;
            return true;
        }
        Run = 1;
        for (var k = 1; k <= Count; k++)
        {
            var i = (Current + k) % Count;
            if (!Done(i) && Band[i] <= Open)
            {
                // a once-parked spot, the only one left: a cleared one of the lap comes in between (Model.Park.cs)
                if (i == Current && _parks.ContainsKey(i) && Between(i) is { } j) (Current, Filler) = (j, true);
                else Current = i;
                return true;
            }
        }
        return false;
    }

    public string Line(string label) =>
        (Lap > 1 ? LapLine(label) : $"Spot {Current + 1}/{Count}: {label}  traded {Wins[Current]}/{_need}") + (StageNow < Top ? $"  slow killer: {SlowReactS:0.#} s" : "")
        + (Run > 1 ? $"  again {Run}/{Block}" : "");

    public string Footer(double secondsLeft) =>
        (Lap > 1 ? LapFooter : $"need {_need} full-speed trades a spot · cleared {ClearedCount}/{Count}") + $" · {DrillKit.Clock(secondsLeft)} left"
        + BandText();
}
