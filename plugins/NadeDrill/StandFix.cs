// NadeDrill: a book "jumpthrow" that is a standing throw (review 1798456040: CT Spawn From Tetris; all
// 10 of its landings had 0 u/s up, both real jumps burst 816 and 865 u off, and a 2.3° low miss said
// "JUMPTHROW: you didn't jump", so he jumped). Once StandFix.Min throws of a jumpthrow lineup landed
// under UpRange.Jumped u/s up this session and none landed with a jump, its spot becomes a standing
// throw for the rest of the session: the call says "CT Spawn: left click", no why asks for the jump,
// its rows log "how_fixed": true. Counted with UpRange.cs's landed throws, so a hot reload reads it
// back from the session's rows (SameMiss.cs SameLoad). Mirrored by coach.nadevz.standing.
namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>The book says jumpthrow, his landed throws this session say standing.</summary>
    public bool HowFixed { get; private set; }

    public void Stand()
    {
        if (!Jumps) return;
        (How, HowFixed) = ("throw", true);
        if (Vel is { Length: 3 } v) Vel = new[] { v[0], v[1], 0f };
    }
}

public static class StandFix
{
    public const int Min = 3;   // coach.nadevz.STAND_MIN

    public static bool Is(int stood, int jumped) => stood >= Min && jumped == 0;

    /// <summary>The rule replayed on the Tetris lineup's throws.</summary>
    public static bool RuleOk()
    {
        var s = new Spot { How = "jumpthrow", Click = "left", Callout = "CT Spawn", Vel = new[] { 0f, 0f, 280f } };
        var asked = Release.Parts(s, 0f, null, "left").Count == 1;
        s.Stand();
        return !Is(Min - 1, 0) && !Is(Min, 1) && Is(Min, 0) && asked && s.HowFixed && !s.Jumps
            && Release.Parts(s, 0f, null, "left").Count == 0 && NadeDrill.Action(s) == "left click";
    }
}

public sealed partial class NadeDrill
{
    readonly Dictionary<string, int> _stoodLand = new();   // a lineup's landed throws this session without a jump

    /// <summary>A throw's speed up joins its lineup's (UpRange.cs UpAdd); its spots turn standing once the rule holds.</summary>
    void StandAdd(string label, bool landed, double? vz)
    {
        if (!landed || vz is not < UpRange.Jumped) return;
        var n = _stoodLand[label] = _stoodLand.GetValueOrDefault(label) + 1;
        if (!StandFix.Is(n, _upLand.GetValueOrDefault(label)?.Count ?? 0) || _d.Session is not { } s) return;
        foreach (var x in s.Spots.Where(x => x.Label == label && x.Jumps))
        {
            x.Stand();
            _d.Console($"{label}: {n} landed without a jump: a standing throw, {Action(x)}");
        }
    }
}
