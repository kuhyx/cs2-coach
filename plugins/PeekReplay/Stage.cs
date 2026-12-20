// A difficulty ladder for the spots he can't win (idea 1797684198-0; review 1797684198: Mid Doors vs CTSpawn went
// 0 for 9, Mid Doors vs Long A had 1 counted win in 9, the same misses again and again at 1 HP against a full-armour
// bot). Ported from the trade drill's (idea 1797606066-3, plugins/TradeDrill/Model.cs). Every spot starts on Top,
// today's drill. Its reps at a stage are its record there ('W' a counted win: head first or one shot, not moving,
// no hint; 'L' anything else): DropReps of them with no 'W' take it one stage down, RaiseWins 'W' in its last
// RaiseReps take a lower stage one up; a move starts the record again. Stage 0: the killer (and a second enemy)
// has no helmet, so a USP or P250 head tap kills, and his reaction (Spot.ReactS, varied or not) is LowReactX
// slower. Only Top wins clear a spot (Progress.Record): a win below it is no counted win and no body-first one.
// The review's stage 1 (helmet on, he at 100 HP) is left out: he stays at 1 HP, no armor, on every stage (kuhy,
// 2026-12-17, Game.Fragile: "ALWAYS make me have LOWEST POSSIBLE HP, and NO ARMOR AT ALL"), and without the HP it
// is Top. The HUD's "last 3" shows the stage's record below Top, with "stage 0/1" (Line, Footer). Plain C#.
namespace PeekReplay;

public sealed partial class Progress
{
    public const int Top = 1, DropReps = 6, RaiseWins = 2, RaiseReps = 3;
    public const float LowReactX = 1.5f;
    /// <summary>Per spot: its stage, and its record at that stage (oldest first, the last DropReps reps).</summary>
    public int[] Stage = Array.Empty<int>();
    string[] _steps = Array.Empty<string>();
    /// <summary>The last recorded rep's step: +1 up, -1 down, 0 none.</summary>
    public int Moved { get; private set; }
    /// <summary>The last recorded rep was a 'W' of the ladder (the row's "stage_win").</summary>
    public bool StageWin { get; private set; }

    void StageInit(int spots)
    {
        Stage = Enumerable.Repeat(Top, spots).ToArray();
        _steps = Enumerable.Repeat("", spots).ToArray();
    }

    /// <summary>The current spot is below Top: its wins don't clear it.</summary>
    public bool Low => Count > 0 && Stage[Current] < Top;

    /// <summary>A rep of the current spot (Record, before anything else): its record and step. True if it was below Top.</summary>
    bool Ladder(bool win)
    {
        var i = Current;
        var was = Stage[i];
        StageWin = win;
        var s = _steps[i] + (win ? "W" : "L");
        s = s[Math.Max(0, s.Length - DropReps)..];
        Moved = Stage[i] < Top && s[Math.Max(0, s.Length - RaiseReps)..].Count(c => c == 'W') >= RaiseWins ? 1
            : Stage[i] > 0 && s.Length >= DropReps && !s.Contains('W') ? -1 : 0;
        Stage[i] += Moved;
        _steps[i] = Moved == 0 ? s : "";
        return was < Top;
    }

    /// <summary>Lap 1's "last 3" below Top: the stage's record and the stage.</summary>
    string StageLast => $"last {RaiseReps}: " + string.Join(' ', _steps[Current][Math.Max(0, _steps[Current].Length - RaiseReps)..]
        .PadRight(RaiseReps, '-').ToCharArray()) + $"  stage {Stage[Current]}/{Top}";
    string LapStage => Lap > 1 && Low ? $"  stage {Stage[Current]}/{Top}" : "";
    string StageFooter => $"stage {Stage[Current]}/{Top}: no helmet, slower bot, a win here doesn't clear; " +
        $"{RaiseWins} head-first or one-shot wins in {RaiseReps} reps go up";

    /// <summary>A build before the ladder keeps none: every spot on Top.</summary>
    void LoadStage(Saved k)
    {
        if (k.Stage?.Length != Count || k.Steps?.Length != Count) return;
        for (var i = 0; i < Count; i++) (Stage[i], _steps[i]) = (Math.Clamp(k.Stage[i], 0, Top), k.Steps[i] ?? "");
    }
    int[] SaveStage => Stage.ToArray();
    string[] SaveSteps => _steps.ToArray();
}
