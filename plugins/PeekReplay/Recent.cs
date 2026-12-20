// Lap 1 clears a spot on its recent record (idea 1797601184-0; review 1797601184: spots 11, 5 and 3 cleared
// on 2 counted wins in 10-11 reps, 8 of them lost, so "cleared" meant 20 %): its last Window reps need N
// counted wins (head first or one shot, not moving, no hint, not swapped: Progress.Record), wins older than
// that don't count. The HUD names them next to the spot ("last 3: W L W", oldest first, "-" a rep not taken
// yet), and the end row's "cleared_after" says how many reps each spot took (PeekReplay.End.cs), so the coach
// can rank the hardest spots across sessions. The later laps keep their N in a row (Streak).
// Plain C#, as Model.cs.
namespace PeekReplay;

public sealed partial class Progress
{
    public const int Recent = 3;
    /// <summary>The reps that count toward clearing a spot in lap 1 (its wins needed, if more).</summary>
    public int Window => Math.Max(Recent, _need);
    /// <summary>Per spot, its last Window reps, oldest first: 'W' a counted win, 'L' anything else.</summary>
    public readonly string[] Last;
    /// <summary>Per spot, its reps (Tries) when lap 1 cleared it; 0: not cleared in lap 1.</summary>
    public readonly int[] After;

    public string LastText => BackText ?? (Low ? StageLast : $"last {Window}: " + string.Join(' ', Last[Current].PadRight(Window, '-').ToCharArray()));

    /// <summary>A rep recorded at the current spot (Record): its record, and lap 1's clear once N of it are wins.</summary>
    void Mark(bool counted)
    {
        var s = Last[Current] + (counted ? "W" : "L");
        Last[Current] = s[Math.Max(0, s.Length - Window)..];
        if (Lap == 1 && After[Current] == 0 && Last[Current].Count(c => c == 'W') >= _need) After[Current] = Tries[Current];
    }

    /// <summary>A build before the recent record kept none: the spots it had cleared (N wins in all) stay cleared.</summary>
    void LoadRecent(Saved k)
    {
        if (k.Last?.Length == Count && k.After?.Length == Count)
        {
            for (var i = 0; i < Count; i++) Last[i] = k.Last[i] ?? "";
            k.After.CopyTo(After, 0);
            return;
        }
        for (var i = 0; i < Count; i++) After[i] = Wins[i] >= _need ? Tries[i] : 0;
    }

    /// <summary>The end row's "cleared_after": label -> the reps lap 1 took to clear it, null if it didn't.</summary>
    public Dictionary<string, object?> ClearedAfter(IReadOnlyList<Spot> spots)
    {
        var m = new Dictionary<string, object?>();
        for (var i = 0; i < Count && i < spots.Count; i++) m[spots[i].Label] = After[i] > 0 ? After[i] : null;
        return m;
    }
}
