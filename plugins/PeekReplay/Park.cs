// A cap on a spot's reps in the later laps (idea 1797601701-0; review 1797601701: in lap 2 B vs Catwalk ran alone for
// 79 reps in a row, about 626 s, never 3 head-first wins in a row, with 8 moving first shots in 14 reps along the way).
// After lap 1 a spot not cleared at its Cap-th rep of the later laps (LaterCap, 15; the self-test's TestCap), or with
// MovingCap first shots on the move in its last MovingReps reps there, is parked for the rest of the block (this
// session, coach.blocks): Next skips it, its block repeat too, and NewLap leaves it out, so the lap goes on with the
// other spots and, with none left, the next lap brings the cleared ones back as rechecks. Every spot parked: all come
// back, their counts anew. Park(i, why, until) parks till any lap (Never: the block's end), for a park till the next
// lap (idea 1797685314-1) to reuse. Plain C#, as Model.cs.
namespace PeekReplay;

public sealed partial class Progress
{
    public const int LaterCap = 15, MovingCap = 4, MovingReps = 10, TestCap = 3;
    public const int Never = int.MaxValue;
    /// <summary>A spot's reps in the later laps before it is parked (the self-test sets TestCap).</summary>
    public int Cap { get; set; } = LaterCap;
    int[] _parked = Array.Empty<int>(), _later = Array.Empty<int>();  // parked till that lap (0: not); later-lap reps
    string[] _moves = Array.Empty<string>();  // its last MovingReps later-lap reps: 'M' a first shot on the move
    /// <summary>Why the last recorded rep parked its spot ("reps", "moving"), else null.</summary>
    public string? Parking { get; private set; }

    void ParkInit(int spots)
    {
        (_parked, _later) = (new int[spots], new int[spots]);
        _moves = Enumerable.Repeat("", spots).ToArray();
    }

    public bool Parked(int i) => _parked[i] > Lap;
    /// <summary>A lap over with no miss in it and no spot parked (skipped ones aside): the only early end of a map
    /// (kuhy, 2027-01-02: Mirage ended after 8 of its 50 minutes, 2 of 9 spots cleared and 7 parked; "IF I manage to
    /// do PEEK YOUR DRILLS perfectly on one of them THEN move me to the next map").</summary>
    public bool Perfect => Enumerable.Range(0, Count).All(i => _gone.Contains(i) || (!Miss[i] && !Parked(i)));
    /// <summary>Still to play in this lap: not cleared, not parked.</summary>
    bool Open(int i) => !Cleared(i) && !Parked(i);
    /// <summary>Back in the next lap (NewLap): not parked past it, not skipped (PeekReplay.Skip.cs).</summary>
    bool Back(int i) => !_gone.Contains(i) && _parked[i] <= Lap + 1;
    public int LaterReps => _later[Current];
    public int LaterMoving => _moves[Current].Count(c => c == 'M');

    /// <summary>A rep recorded at the current spot (its row, after Record): a later lap's spot not cleared at Cap reps
    /// there, or MovingCap moving first shots in its last MovingReps, is parked for the block. Returns why, or null.</summary>
    public string? Capped(bool moving)
    {
        Parking = null;
        if (Lap == 1 || Count == 0) return null;
        var i = Current;
        _later[i]++;
        var s = _moves[i] + (moving ? "M" : "-");
        _moves[i] = s[Math.Max(0, s.Length - MovingReps)..];
        if (Cleared(i)) return null;
        var why = _later[i] >= Cap ? "reps" : LaterMoving >= MovingCap ? "moving" : null;
        if (why != null) Park(i, why, Never);
        return why;
    }

    /// <summary>Park spot i till lap `until` (Never: the block's end); it stays in the lap's misses.</summary>
    public void Park(int i, string why, int until)
    {
        (_parked[i], Miss[i], Parking) = (until, true, why);
    }

    /// <summary>Parking switched off in chat: nothing stays parked.</summary>
    public void Free() => Array.Clear(_parked);
    /// <summary>NewLap, first: every spot parked past the next lap brings them all back, their counts anew.</summary>
    void Unpark()
    {
        if (Enumerable.Range(0, Count).Any(Back)) return;
        for (var i = 0; i < Count; i++) (_parked[i], _later[i], _moves[i]) = (0, 0, "");
    }

    /// <summary>A spot parked for the block (NewLap's flash).</summary>
    bool Benched => Enumerable.Range(0, Count).Any(i => _parked[i] == Never);

    /// <summary>A build before parking keeps none: no spot parked, the counts start at the reload.</summary>
    void LoadPark(Saved k)
    {
        if (k.Parked?.Length != Count || k.Later?.Length != Count || k.Moves?.Length != Count) return;
        for (var i = 0; i < Count; i++) (_parked[i], _later[i], _moves[i]) = (k.Parked[i], k.Later[i], k.Moves[i] ?? "");
    }
}
