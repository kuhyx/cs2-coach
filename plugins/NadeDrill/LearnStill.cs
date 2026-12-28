// NadeDrill: a shown throw with a jump, or with his feet off the spot, isn't a learned picture either
// (review 1798457114: on Garden's exact angles he jumped, 158 u/s up, from 58 u off the ring; the throw
// passed as his demo and the first blind throw after it bounced 931 u off). Two more reasons for
// LearnVoid.cs's void, on a lineup thrown standing or crouched (StandOff.Still; one on the move leaves
// its spot on purpose): a lineup with no jump released at over LearnStill.Vz up (a jumpthrow's 125 to 169 u/s
// is the throw itself), and his feet over StandOff.Ring (the outer blue ring) off the spot, a
// jumpthrow's too. The same repeat and the same count (Tally.Void, MaxVoids), whatever the reasons were.
// One sentence, what to do: "Stand still, no jump" ("Crouch, no jump"), "Stay in the blue ring". With
// more than one reason the one that throws the burst furthest off is said: the jump (as TechHint.First),
// the wrong click (LearnVoid.cs's own text), his feet, the mouse. The row says it: "void_why": "jump",
// "feet" or null; "vz" and "stand_off" have the numbers, "still_rule_ok" the rule replayed on kuhy's own
// throws (a jumpthrow is never void for its jump, a run or walk throw never for either). Such a throw is never his own picture's
// candidate (OwnPic.cs), however it landed: it was not thrown as the lineup is.
// Self-test (coach.nadestill): the staged copy's first shown throw is jumped and off the spot (the jump
// is said), its second and third are off the spot; the third goes on, one count for both reasons.
using System.Numerics;
using CounterStrikeSharp.API.Core;

namespace NadeDrill;

public static class LearnStill
{
    public const float Vz = 50f;       // u/s up at the release: his shown throws are at 0 or over 120
    public const string Feet = "Stay in the blue ring";
    public const string Test = " (still) (learn)";   // the staged copy's label ends so (coach.nadestill.STILL)
    public const float TestVz = 158f;

    public static string Jump(Spot s) => s.Move == "crouching" ? "Crouch, no jump" : "Stand still, no jump";

    /// <summary>"jump", "feet" or null (neither) of a shown throw of `s` released `vz` u/s up, his feet `off`
    /// ([dx, dy], null: not read) from its Pos; `clicked`: the click was wrong, which is said before the feet.</summary>
    public static string? Why(Spot s, float vz, float[]? off, bool clicked)
    {
        if (!StandOff.Still(s)) return null;
        if (!s.Jumps && vz > Vz) return "jump";
        return !clicked && off != null && MathF.Sqrt(off[0] * off[0] + off[1] * off[1]) > StandOff.Ring ? "feet" : null;
    }

    /// <summary>The rule replayed on his throws of 2026-12-28 and on every way a lineup is thrown.</summary>
    public static bool RuleOk()
    {
        float[] on = { 0f, 0f }, garden = { 12.2f, -56.9f }, tunnels = { 9f, 24f };
        Spot Of(string how, string move) => new() { How = how, Move = move };
        Spot stand = Of("throw", "standing"), jump = Of("jumpthrow", "standing"), duck = Of("throw", "crouching");
        var moving = new[] { "W", "running", "running_one_step", "running_two_steps", "walking_one_step", "other" };
        return Why(stand, 153f, on, false) == "jump" && Why(stand, 158f, garden, false) == "jump" && Why(duck, 158f, on, true) == "jump"
            && Why(stand, 0f, garden, false) == "feet" && Why(stand, 0f, garden, true) == null && Why(stand, 0f, on, false) == null
            && Why(stand, Vz, new[] { StandOff.Ring, 0f }, false) == null && Why(stand, 0f, null, false) == null
            && Why(jump, 169f, on, false) == null && Why(Of("jumpthrow", "crouching"), 150f, on, false) == null
            && Why(jump, 169f, tunnels, false) == "feet"
            && moving.All(m => Why(Of("throw", m), 158f, garden, false) == null && Why(Of("jumpthrow", m), 169f, garden, false) == null);
    }
}

public sealed partial class NadeDrill
{
    string? _voidWhy;   // the row's "void_why"
    int _stillTests;    // self-test: the staged copy's shown throws so far

    /// <summary>LearnVoid's: the sentence of a shown throw jumped on a lineup with no jump, or (its click
    /// right: `clicked` false) thrown with his feet off the spot; null: neither.</summary>
    string? StillVoid(Spot s, bool clicked)
    {
        _voidWhy = null;
        if (!_shown) return null;
        _voidWhy = LearnStill.Why(s, _vz, s.Pos is { Length: 3 } p && _feet is { } f ? StandOff.Of(f, p) : null, clicked);
        return _voidWhy switch { "jump" => LearnStill.Jump(s), "feet" => LearnStill.Feet, _ => null };
    }

    /// <summary>Self-test, before the release is read: the staged copy's bad shown throws (see the file).</summary>
    void StillTest(CCSPlayerPawn pawn)
    {
        if (!_d.Test || !_shown || Current is not { } s || !s.Label.EndsWith(LearnStill.Test) || pawn.AbsOrigin is not { } o || ++_stillTests > 3) return;
        if (_stillTests == 1) _testUp = LearnStill.TestVz;   // TechSwitch.cs Up
        var y = pawn.EyeAngles.Y * MathF.PI / 180f;
        pawn.Teleport(new Vector3(o.X - StandOff.TestLeft * MathF.Sin(y), o.Y + StandOff.TestLeft * MathF.Cos(y), o.Z), null, null);
        _d.Trace($"test: shown throw {_stillTests} off the spot{(_stillTests == 1 ? ", jumped" : "")}");
    }
}
