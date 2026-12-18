// NadeDrill: only lineups thrown standing or crouched (coach.nadedrill.teachable; kuhy 2026-12-18:
// hold W jumpthrows are "way too complicated", first master jump, regular, crouch and crouch jump
// throws). A session that still has one on the move (a spot file written before teachable(),
// review 1797595598: 5 of the 10 spots served were hold-W jumpthrows, 0/13 on them) drops those
// spots on load and says so in one row, {"event": "skipped", "why": "moving lineup", "n": N}; a
// hot reload of the same session drops them again, with no second row.
namespace NadeDrill;

public sealed partial class NadeDrill
{
    /// <summary>The moves taught (a spot with none is standing).</summary>
    public static bool Still(Spot x) => x.Move is null or "standing" or "crouching";

    void DropMoving()
    {
        var n = _d.Session?.Spots.RemoveAll(x => !Still(x)) ?? 0;
        if (n == 0) return;
        _d.Trace($"{n} lineups on the move dropped");
        if (_d.Kept<Tally.Saved>() == null)
            _d.Row(new Dictionary<string, object?> { ["event"] = "skipped", ["why"] = "moving lineup", ["n"] = n });
    }
}
