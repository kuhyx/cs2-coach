// The drill without the game: session file, spot rotation, HUD text (Side, Pose and
// Path16 are DrillCore's, plugins/DrillCore/Game.cs).
// No CounterStrikeSharp types here, so this part is plain C#.
using System.Text.Json.Serialization;
using DrillCore;

namespace PeekReplay;

/// <summary>One lost duel to replay (written by coach.peekreplay).</summary>
public sealed class Spot
{
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    [JsonPropertyName("count")] public int Count { get; set; } = 1;
    [JsonPropertyName("me")] public Side Me { get; set; } = new();
    [JsonPropertyName("killer")] public Side Killer { get; set; } = new();
    /// <summary>The killer's path: [t, x, y, z, yaw, pitch], t in s before my death (&lt;= 0), 16 a second.</summary>
    [JsonPropertyName("frames")] public List<float[]> Frames { get; set; } = new();
    /// <summary>My path, same layout: only the self-test uses it (the bot playing me walks it).</summary>
    [JsonPropertyName("me_frames")] public List<float[]> MeFrames { get; set; } = new();
    /// <summary>Trace time at which the bot stops replaying and fights (just before his first recorded shot).</summary>
    [JsonPropertyName("engage_t")] public float EngageT { get; set; }
    /// <summary>His reaction once he sees me or hears me shoot (from the recording).</summary>
    [JsonPropertyName("react_s")] public float ReactS { get; set; } = 0.3f;
    /// <summary>My gun's accurate speed (u/s): a first shot faster is on the move (PeekReplay.Stop.cs).</summary>
    [JsonPropertyName("limit")] public float Limit { get; set; }
    /// <summary>The grenades he died holding (me.nades, coach.peeknades): Place gives them (PeekReplay.Nades.cs).</summary>
    [JsonPropertyName("nades")] public List<string> Nades { get; set; } = new();
    /// <summary>A second enemy's path, same layout (coach.peekother): a second bot walks it (PeekReplay.Other.cs).</summary>
    [JsonPropertyName("swing")] public float Swing { get; set; }  // he lost it moving at this u/s: a swing rep (Swing.cs)
    [JsonPropertyName("other")] public List<float[]>? Other { get; set; }

    /// <summary>Why it came back from rest (coach.peekpool came_back), null: it did not (Back.cs).</summary>
    [JsonPropertyName("back")] public string? Back { get; set; }

    public float Start => Frames.Count > 0 ? Frames[0][0] : 0f;
    public float End => Frames.Count > 0 ? Frames[^1][0] : 0f;
}

/// <summary>session.json: the common part (DrillCore.DrillSession) plus the spots and wins needed.</summary>
public sealed class Session : DrillSession
{
    [JsonPropertyName("wins_needed")] public int WinsNeeded { get; set; } = 2;
    /// <summary>After the first lap: head-first wins in a row a spot needs (Progress.NewLap).</summary>
    [JsonPropertyName("lap_wins")] public int LapWins { get; set; } = 3;
    /// <summary>Another map has duels not cleared today: lap 1 all cleared ends "complete", the coach
    /// starts that map (coach.refill; kuhy, 93b6e1: "practicing OTHER lost duels I had on OTHER MAPS").</summary>
    [JsonPropertyName("more_maps")] public bool MoreMaps { get; set; }
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
    /// <summary>The first spot, 1-based (0: the first): a session resumed after a crash today on this map
    /// starts at the crashed one's last spot (coach.history.resume); the round robin goes on from there.</summary>
    [JsonPropertyName("start_spot")] public int StartSpot { get; set; }
}

/// <summary>Wins and tries per spot; which spot comes next; the HUD line. Lap 1 clears a spot on its recent record,
/// N counted wins in its last 3 reps (Recent.cs). Only a win whose first hit was
/// on the head counts toward clearing (review 1797519465: Connector vs CTSpawn was cleared with 2
/// body-first wins, while the drill's gate is head-first %); a body-first win is kept apart (Body), and so is one
/// whose first shot was on the move (idea 1797519465-5: a moving first shot can't be head first).
/// Laps (idea 1797519465-4: all 9 spots cleared after 4 of his 10 minutes; spot 1 with 3 timeouts got
/// the same 2 wins as Palace, won in one shot both times): lap 1 needs N head-first wins a spot. Once
/// every spot of a lap is cleared, the next lap has only the spots that had a miss in it (a loss, a
/// timeout or a body-first win; all of them if none had), and each needs LapWins head-first wins in a
/// row: a miss starts its run again. The session ends only when the time is up.
/// A first hit that killed counts as head first (kuhy, 2026-12-18, with an AWP: "DEMANDING from me that
/// I hit the HEAD with it to pass is stupid").
/// Hints (idea 1797596495-1, PeekReplay.Hint.cs): after a timeout_unseen or HintAfter losses in a row on a
/// spot (lost, spray_miss, pistol_spam, no_followup, moved_burst or stayed_after_miss; any other rep ends the row), its next HintReps reps show where the fight was;
/// a hinted win is a miss, it doesn't clear the spot.
/// Blocks (idea 1797596495-2: spot 10 got 6 tries 70 s apart; spots 6 and 11 were fixed once tried close
/// together): a miss serves its spot again at once, up to Block tries in a row ("again 2/3" on the HUD);
/// a counted win or the Block-th try moves on in lap order.</summary>
public sealed partial class Progress
{
    public const int HintReps = 2, HintAfter = 2, Block = 3;
    readonly int _need, _lapNeed;
    public readonly int[] Wins, Tries, Body, Streak;  // Streak: head-first wins in a row, this lap
    public readonly int[] Hints, Lost;                 // hinted reps left; losses in a row (both across laps)
    public readonly bool[] In, Miss;                   // In this lap; a miss in this lap
    public readonly bool[] Steady;  // lost twice in a row: the replay's own timing until its next counted win (PeekReplay.Jitter.cs)
    public int Current { get; private set; }
    public int Lap { get; private set; } = 1;
    /// <summary>The current spot's try in a row (its block); the last rep recorded was a miss.</summary>
    public int Run { get; private set; } = 1;
    bool _again;

    public Progress(int spots, int winsNeeded, int lapWins = 3, int start = 0)
    {
        Current = Math.Clamp(start, 0, Math.Max(0, spots - 1));
        _need = Math.Max(1, winsNeeded);
        _lapNeed = Math.Max(1, lapWins);
        Wins = new int[spots];
        Tries = new int[spots];
        Body = new int[spots];
        Streak = new int[spots];
        Hints = new int[spots];
        Lost = new int[spots];
        In = Enumerable.Repeat(true, spots).ToArray();
        Miss = new bool[spots];
        Steady = new bool[spots];
        Last = Enumerable.Repeat("", spots).ToArray();
        After = new int[spots];
        StageInit(spots);  // Stage.cs
        ParkInit(spots);   // Park.cs
    }

    public int Count => Wins.Length;
    public int Need => Lap == 1 ? _need : _lapNeed;

    /// <summary>Kept across a hot reload (DrillCore Keep.cs); a build before laps keeps none of them.</summary>
    public sealed record Saved(int[] Wins, int[] Tries, int Current, int[]? Body = null,
        int Lap = 1, int[]? Streak = null, bool[]? In = null, bool[]? Miss = null, int[]? Hints = null, int[]? Lost = null,
        int Run = 1, bool Again = false, bool[]? Steady = null, string[]? Last = null, int[]? After = null,
        int[]? Stage = null, string[]? Steps = null, int[]? Parked = null, int[]? Later = null, string[]? Moves = null);
    public Saved Save() => new(Wins.ToArray(), Tries.ToArray(), Current, Body.ToArray(), Lap, Streak.ToArray(),
        In.ToArray(), Miss.ToArray(), Hints.ToArray(), Lost.ToArray(), Run, _again, Steady.ToArray(),
        Last.ToArray(), After.ToArray(), SaveStage, SaveSteps, _parked.ToArray(), _later.ToArray(), _moves.ToArray());
    public void Load(Saved k)
    {
        if (k.Wins.Length != Count || k.Tries.Length != Count) return;
        k.Wins.CopyTo(Wins, 0);
        k.Tries.CopyTo(Tries, 0);
        if (k.Body?.Length == Count) k.Body.CopyTo(Body, 0);  // a build before Body: none
        if (k.Hints?.Length == Count && k.Lost?.Length == Count)  // a build before hints: none
        {
            k.Hints.CopyTo(Hints, 0);
            k.Lost.CopyTo(Lost, 0);
        }
        if (k.Streak?.Length == Count && k.In?.Length == Count && k.Miss?.Length == Count)
        {
            Lap = Math.Max(1, k.Lap);
            k.Streak.CopyTo(Streak, 0);
            k.In.CopyTo(In, 0);
            k.Miss.CopyTo(Miss, 0);
        }
        if (k.Steady?.Length == Count) k.Steady.CopyTo(Steady, 0);  // a build before varied timing: none
        Current = Math.Clamp(k.Current, 0, Math.Max(0, Count - 1));
        Run = Math.Clamp(k.Run, 1, Block);  // a build before blocks: 1, no repeat
        _again = k.Again;
        LoadRecent(k);
        LoadStage(k);
        LoadPark(k);
    }
    /// <summary>Cleared in this lap (a spot not in the lap is done).</summary>
    public bool Cleared(int i) => !In[i] || (Lap == 1 ? After[i] > 0 : Streak[i] >= Need);
    public int ClearedCount => Enumerable.Range(0, Count).Count(Cleared);
    public int LapCount => In.Count(x => x);
    public int LapCleared => Enumerable.Range(0, Count).Count(i => In[i] && Cleared(i));

    /// <summary>The current spot's next rep is hinted.</summary>
    public bool Hint => Count > 0 && Hints[Current] > 0;
    /// <summary>The last rep recorded brought its spot's hints.</summary>
    public bool NewHint { get; private set; }
    /// <summary>The current spot's next rep varies the killer's timing: it has a counted win and is not Steady.</summary>
    public bool Varied => Count > 0 && Wins[Current] > 0 && !Steady[Current];

    /// <summary>A rep of the current spot; true if it counts as a win (won, first hit on the head or a kill, no hint).
    /// Anything else is a miss: the spot goes into the next lap, and its run this lap starts again.
    /// `unseen` (a timeout_unseen) or HintAfter `lost` reps in a row: its next HintReps reps are hinted.</summary>
    public bool Record(bool won, bool clean, bool hinted = false, bool unseen = false, bool lost = false)
    {
        var low = Ladder(won && clean && !hinted);  // Stage.cs: a win below Top doesn't clear
        Tries[Current]++;
        if (hinted && Hints[Current] > 0) Hints[Current]--;
        Lost[Current] = lost ? Lost[Current] + 1 : 0;
        Steady[Current] |= Lost[Current] >= HintAfter;  // twice in a row (HintAfter): relearn it on the replay's timing
        NewHint = unseen || Lost[Current] >= HintAfter;
        if (NewHint)
        {
            Hints[Current] = HintReps;
            Lost[Current] = 0;
        }
        if (won && clean && !hinted && !low)
        {
            Wins[Current]++;
            Streak[Current]++;
            Steady[Current] = false;
            _again = false;
            Mark(true);
            return true;
        }
        if (won && !hinted && !clean) Body[Current]++;  // a hinted win is no body-first one, nor one below Top
        Streak[Current] = 0;
        Miss[Current] = true;
        _again = true;
        Mark(false);
        return false;
    }

    /// <summary>After a miss, the same spot again until its Block-th try in a row (not on a skip, F7). Else round
    /// robin over the spots of this lap not cleared yet, after the current one. False when all are cleared.</summary>
    public bool Next(bool skip = false)
    {
        var again = _again && !skip && Run < Block && Open(Current);  // Park.cs: not parked
        _again = false;
        if (again)
        {
            Run++;
            return true;
        }
        Run = 1;
        for (var k = 1; k <= Count; k++)
        {
            var i = (Current + k) % Count;
            if (Open(i))
            {
                Current = i;
                return true;
            }
        }
        return false;
    }

    /// <summary>Every spot of this lap cleared: the next lap, of the spots with a miss in it (none: all).
    /// Returns the flash that tells it.</summary>
    public string NewLap()
    {
        Unpark();  // Park.cs: a spot parked for the block stays out
        var next = Enumerable.Range(0, Count).Where(i => In[i] && Miss[i] && Back(i)).ToArray();
        var clean = next.Length == 0;
        if (clean) next = Enumerable.Range(0, Count).Where(Back).ToArray();
        Lap++;
        for (var i = 0; i < Count; i++)
        {
            In[i] = next.Contains(i);
            Miss[i] = false;
            Streak[i] = 0;
        }
        Current = next[0];
        return $"Lap {Lap}: " + (clean ? (Benched ? "every spot but the parked again" : "no miss in the last one, every spot again") : $"the {next.Length} spots you missed")
            + $", {_lapNeed} head-first or one-shot wins in a row each";
    }

    public string Line(string label) => (Lap == 1
        ? $"Spot {Current + 1}/{Count}: {label}  {LastText}" +
          (Body[Current] > 0 ? $" (+{Body[Current]} body first or moving, not counted)" : "")
        : $"Lap {Lap}, spot {Current + 1}/{Count}: {label}  head-first or one-shot wins in a row {Streak[Current]}/{Need}{LapStage}")
        + (Run > 1 ? $"  again {Run}/{Block}" : "") + (Varied ? "  timing varied" : "")
        + (Hint ? "  hint: the marks show where the fight was, a win here doesn't count" : "");

    public string Footer(double secondsLeft) => (Low ? StageFooter : Lap == 1
        ? $"need {_need} head-first or one-shot wins (W) in a spot's last {Window} reps · cleared {ClearedCount}/{Count}"
        : $"lap {Lap}: {_lapNeed} head-first or one-shot wins in a row a spot (a miss starts again) · cleared {LapCleared}/{LapCount}")
        + $" · {DrillKit.Clock(secondsLeft)} left";
}
