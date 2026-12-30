// NadeDrill's Tally kept across a hot reload (DrillCore Keep.cs): out of Model.cs for its size.
namespace NadeDrill;

public sealed partial class Tally
{
    /// <summary>Kept across a hot reload (DrillCore Keep.cs).</summary>
    public sealed record Saved(int First, int FirstLanded, int Current, int Try, int Throws, int Visits, int Misses = 0,
                               string Level = "blind", int Streak = 0, int MissRun = 0, double IdleS = 0, int Tests = -1,
                               Kept? Retest = null, bool Brief = false, int SparesIn = 0, int Lap = 0,
                               bool LastCentred = true, int Edges = 0, int[]? EdgeOut = null, Dictionary<int, string>? Up = null, int[]? Pair = null,
                               Dictionary<int, int>? Switch = null, int[]? Weak = null, int[]? Bad = null, List<Mix>? Mixes = null, bool Mixing = false, int[]? Lifted = null);
    public Saved Save() => new(_first, _firstLanded, Current, Try, Throws, Visits, Misses, Level, Streak, MissRun, IdleS, _tests,
        KeepRetests(), Brief, SparesIn, Lap, _lastCentred, _edges, _edgeOut.ToArray(), Raised(), KeepPair(), Switches(), WeakSpots.ToArray(), _bad.ToArray(), _mixes.ToList(), _mixing, _lifted.ToArray());
    public void Load(Saved k)
    {
        (_spots, SparesIn, Lap) = (_spots - SparesIn + Math.Max(0, k.SparesIn), Math.Max(0, k.SparesIn), k.Lap);   // Spare.cs
        (_first, _firstLanded, Current, Try, Throws, Visits, Misses, Level, Streak, MissRun, IdleS, _tests) =
        (k.First, k.FirstLanded, Math.Clamp(k.Current, 0, _spots - 1), Math.Clamp(k.Try, 0, _tries - 1), k.Throws, k.Visits,
         Math.Clamp(k.Misses, 0, _tries), k.Level ?? "blind", k.Streak, Math.Clamp(k.MissRun, 0, MissesToSkip - 1), k.IdleS,
         k.Tests < 0 ? k.First : k.Tests);   // saved before Tests: its counted first throws
        LoadRetests(k.Retest);
        LoadMix(k.Mixes, k.Mixing);   // WrongAim.cs
        Brief = k.Brief;   // Help.cs
        _lastCentred = k.LastCentred;   // Clean.cs
        LoadEdge(k.Edges, k.EdgeOut);
        LoadUp(k.Up);   // Promote.cs
        LoadPair(k.Pair);   // WrongCall.cs
        LoadSwitch(k.Switch);   // TechSwitch.cs
        WeakSpots = new((k.Weak ?? Array.Empty<int>()).Where(i => i >= 0 && i < _spots));   // Weak.cs
        LoadBad(k.Bad);   // BadLineup.cs
        LoadLifted(k.Lifted);   // SuspectLift.cs
    }

    /// <summary>The session's seconds with no input (Idle.cs), kept with the rest.</summary>
    public double IdleS { get; set; }
}
