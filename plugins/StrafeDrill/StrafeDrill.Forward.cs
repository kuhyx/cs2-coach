// StrafeDrill's forward-peek reps (review 1797522606-5): in DM many of his first shots come as he
// walks forward around a corner, and the drill only trained A/D stops. A W rep: the screen says
// W, he walks forward at the killer (A and D do nothing, as W and S do nothing in an A-D rep),
// the bot comes in ahead only while he walks forward, and the counter-strafe is a tap of S.
// It is judged as an A-D rep (the same limit, counter, release, still, moving) and counts in the
// same counter-strafed %; the HUD footer and coach.strafedrill's score tell A/D and W/S apart.
// Never mixed with A-D reps (kuhy, 2026-12-18: "I get easily confused"): the W block, the second half
// of a session once his A-D gate passed, at spots ForwardMinDist or more (nearer, a forward walk runs into him).
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float ForwardMinDist = 400f;  // a W rep only at a spot this far or more
    const float ForwardAppearMaxS = 1.5f; // he comes sooner: a long forward walk ends in the killer's lap

    bool _fwd;     // this rep is a W rep: W/S keys and his speed along his view
    bool _wBlock;  // the W block is on: every rep a W rep, at the far spots only

    /// <summary>A new rep: a W rep in the W block, else an A-D one (never mixed in a block).</summary>
    bool PickForward(Spot s) => _wBlock && Far(s);

    static bool Far(Spot s) => s.Dist >= ForwardMinDist && !s.ClosePistol;

    /// <summary>The W block (kuhy, 2026-12-18: one task per block): the session's second half (by laps
    /// when it has laps, else by its clock), only once his A-D gate passed (the session's w_block) and
    /// with a far spot. A title card at the switch; from then on only the far spots are drawn. Tap reps end first.</summary>
    void Block()
    {
        if (_wBlock || _tapRep || _d.Session is not { } se || _tally == null || !WDue(se)) return;
        _wBlock = true;
        _tally.Only = se.Spots.Select(Far).ToArray();
        if (!Far(se.Spots[_tally.Current])) _tally.Skip();
        _d.Flash("PART 3: walk W at him, tap S to stop, then shoot", 4f);
        _d.Row(new Dictionary<string, object?> { ["event"] = "w_block", ["reps"] = _tally.Reps });
    }

    /// <summary>The W block's time has come (StrafeDrill.TapBack.cs asks too).</summary>
    bool WDue(Session se)
    {
        if (TestHold) return false;  // self-test: not before the A-D checks are done (StrafeDrill.TestBlock.cs)
        if (!se.WBlock || _tally == null || !FarLeft(se)) return false;
        return se.Laps > 0 ? _tally.Reps >= se.Laps * se.Spots.Count / 2 : _d.SecondsLeft() <= se.Minutes * 30;
    }

    /// <summary>A far spot not skipped is left: without one there is no W block.</summary>
    bool FarLeft(Session s) => s.Spots.Where((x, i) => Far(x) && !_tally!.Gone(i)).Any();

    /// <summary>The HUD's one instruction line for the block.</summary>
    string Task => _tapRep ? TapTask : _wBlock ? "W: walk forward, tap S, shoot" : "Strafe A-D, tap the other key, shoot";

    string Kind => _tapRep ? "tap" : _fwd ? "w" : "ad";

    /// <summary>The key that moves him his way (+1: left in an A-D rep, forward in a W rep).</summary>
    PlayerButtons WayKey(int side) => _fwd
        ? side > 0 ? PlayerButtons.Forward : PlayerButtons.Back
        : side > 0 ? PlayerButtons.Moveleft : PlayerButtons.Moveright;

    /// <summary>His way along the rep's line: sideways (A-D) or along his view (W).</summary>
    float Way(CCSPlayerController me) => _fwd ? Along(me) : Sideways(me);

    /// <summary>His speed along his view, units/s (forward positive).</summary>
    static float Along(CCSPlayerController me)
    {
        if (me.PlayerPawn.Value is not { AbsVelocity: { } v } pawn) return 0;
        var yaw = pawn.EyeAngles.Y * MathF.PI / 180f;
        return v.X * MathF.Cos(yaw) + v.Y * MathF.Sin(yaw);
    }

    /// <summary>A W rep: his sideways speed is taken out (Game.SideOnly the other way round).</summary>
    static bool ForwardOnly(CCSPlayerController c, float slack = 5f)
    {
        var pawn = c.PlayerPawn.Value;
        if (pawn?.AbsVelocity is not { } v) return false;
        var yaw = pawn.EyeAngles.Y * MathF.PI / 180f;
        float lx = -MathF.Sin(yaw), ly = MathF.Cos(yaw);
        var side = v.X * lx + v.Y * ly;
        if (MathF.Abs(side) < slack) return false;
        pawn.Teleport(null, null, new Vector3(v.X - side * lx, v.Y - side * ly, v.Z));
        return true;
    }

    /// <summary>Every tick of a rep: the keys off its line do nothing (the block's line says which keys).</summary>
    void OneLine(CCSPlayerController me)
    {
        if (_fwd) ForwardOnly(me);
        else Game.SideOnly(me);
    }

    /// <summary>He was above the limit `ago` s back; in a W rep only on his way forward.</summary>
    float? Strafing(float limit, float now) => LastFast(limit) is { } f && (!_fwd || _side > 0) ? now - f : null;

}
