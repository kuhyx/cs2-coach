// A spot where he never sees the bot (review 1797861631: Under A, spot 6 at 277 u, took 19 of 99 reps; it gave all
// 4 PARKED reps, 5 of the 6 unseen timeouts and 3 losses with NO SHOT). Builds on idea 1797772856-3 (an unseen
// timeout adds no weight, StrafeDrill.Unseen.cs) and idea 1797521996-0 (the spray drill's line of sight). From the
// moment the bot appears, every LookS while he walks in (every SeekS until he is seen, StrafeDrill.InSight.cs), and
// once more when the rep ends unseen, a trace runs from his eye (feet + EyeZ) to the bot's chest (feet + ChestZ),
// solid only (players, his own pawn and the bot are not in its way). A timeout he never saw the bot in, with every
// trace blocked, is "blocked": no fail (no lap rep, no weight) and "BLOCKED" on the HUD in place of "NO SHOT". Each
// rep row has "sight_n" (the traces) and "sight_clear"
// (the clear ones). A blocked rep counts in the spot's unseen run (Tally.UnseenN in a row drop it, kept "in a row": a
// seen rep shows he does see the bot there), and the drop's console line gives his place and the bot's. A PARKED
// rep at a spot whose unseen run is on, or whose contact point is blocked from his eye, adds no weight either, and
// leaves the run as it was (the bot never showed).
using System.Numerics;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using V = CounterStrikeSharp.API.Modules.Utils.Vector;

namespace StrafeDrill;

public static class Los
{
    public const float EyeZ = 64f, ChestZ = 48f;  // a standing player's eye and chest over his feet
    const float Through = 0.99f;  // a trace this far to its point met nothing in between
    static readonly TraceOptions Solid = new() { InteractsWith = Contents.Solid };

    public static Vector3? Feet(CCSPlayerController p) =>
        p.PlayerPawn.Value?.AbsOrigin is { } o ? new Vector3(o.X, o.Y, o.Z) : null;

    /// <summary>Nothing solid from his eye to `chest`: true; something: false; null: no pawn or no trace on this server.</summary>
    public static bool? Clear(CCSPlayerController me, Vector3 chest)
    {
        try
        {
            if (me.PlayerPawn.Value is not { } pawn || Feet(me) is not { } f) return null;
            return Trace.TraceEndShape(new V(f.X, f.Y, f.Z + EyeZ), new V(chest.X, chest.Y, chest.Z), pawn, Solid).Fraction >= Through;
        }
        catch (Exception)
        {
            return null;
        }
    }
}

public sealed partial class StrafeDrill
{
    const float LookS = 0.25f;  // a trace to the bot this often while he walks in, once he is seen
    const string BlockedResult = "blocked";
    int _looks, _clearLooks;  // this rep's traces to the bot, the clear ones
    float _lookAt;

    void ResetLook() => (_looks, _clearLooks, _lookAt) = (0, 0, float.MinValue);

    /// <summary>OnTick while he walks in (the first: as he appears), and EndRep (`now` null): his eye to the bot's chest.</summary>
    void Look(CCSPlayerController me, CCSPlayerController bot, float? now = null)
    {
        if (now is { } t && t - _lookAt < (_seenAt == null ? SeekS : LookS)) return;
        var began = System.Diagnostics.Stopwatch.GetTimestamp();  // no using: its TraceOptions hides CounterStrikeSharp's
        _lookAt = now ?? _lookAt;
        if (Los.Feet(bot) is not { } b || Los.Clear(me, b with { Z = b.Z + Los.ChestZ }) is not { } clear) return;
        _looks++;
        if (clear) _clearLooks++;
        if (now is { } at) InSight(me, bot, b, clear, at, began);  // the reaction clock (StrafeDrill.InSight.cs)
    }

    /// <summary>EndRep: an unseen timeout after he appeared, with every trace (one more now) blocked, is "blocked".</summary>
    string Blocked(string result)
    {
        if (result != "timeout_unseen" || _shownAt == null) return result;
        if (_d.Me() is { } me && _d.Bot() is { } bot) Look(me, bot);
        _d.Trace($"sight: {_clearLooks} of {_looks} traces to him clear");
        return _looks > 0 && _clearLooks == 0 ? BlockedResult : result;
    }

    /// <summary>EndRep: a PARKED rep at a spot where he never sees the bot (its last rep blocked or unseen, or its
    /// contact point blocked from his eye) is no bad rep.</summary>
    bool BlindPark(string result, Spot s)
    {
        if (result != "parked" || _tally == null) return false;
        if (_tally.UnseenRun(_tally.Current) > 0) return true;
        return s.Killer.Pos is { Length: 3 } k && _d.Me() is { } me && Los.Clear(me, new Vector3(k[0], k[1], k[2] + Los.ChestZ)) == false;
    }

    Dictionary<string, object?> SightRow() => new() { ["sight_n"] = _looks, ["sight_clear"] = _clearLooks };

    /// <summary>The spot's place, for his console: his feet and the bot's at contact.</summary>
    static string Where(Spot s) =>
        $"you at {Xyz(s.Me.Pos)}, he at {Xyz(s.Killer.Pos)}";

    static string Xyz(float[]? p) => p is { Length: 3 } ? $"{p[0]:0},{p[1]:0},{p[2]:0}" : "-";
}
