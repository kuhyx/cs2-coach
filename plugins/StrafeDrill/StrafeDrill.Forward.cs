// StrafeDrill's forward-peek reps (review 1797522606-5): in DM many of his first shots come as he
// walks forward around a corner, and the drill only trained A/D stops. A W rep: the screen says
// W, he walks forward at the killer (A and D do nothing, as W and S do nothing in an A-D rep),
// the bot comes in ahead only while he walks forward, and the counter-strafe is a tap of S.
// It is judged as an A-D rep (the same limit, counter, release, still, moving) and counts in the
// same counter-strafed %; the HUD footer and coach.strafedrill's score tell A/D and W/S apart.
// Only at spots ForwardMinDist or more (nearer, a forward walk runs into him) and about one rep
// in three there; in the self-test every rep at such a spot (the long spot), with an S tap.
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float ForwardMinDist = 400f;  // a W rep only at a spot this far or more
    const double ForwardShare = 1.0 / 3; // ...about this share of its reps
    const float ForwardAppearMaxS = 1.5f; // he comes sooner: a long forward walk ends in the killer's lap

    bool _fwd;  // this rep is a W rep: W/S keys and his speed along his view

    /// <summary>A new rep: a W rep or an A-D one.</summary>
    bool PickForward(Spot s) => s.Dist >= ForwardMinDist && !s.ClosePistol && (_d.Test || _rng.NextDouble() < ForwardShare);

    string Kind => _fwd ? "w" : "ad";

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

    /// <summary>Every tick of a rep: the keys off its line do nothing; the first time it says so.</summary>
    void OneLine(CCSPlayerController me)
    {
        if (!(_fwd ? ForwardOnly(me) : Game.SideOnly(me)) || _warned) return;
        _warned = true;
        _d.Flash(_fwd ? "W rep: A and D do nothing here." : "A-D only: W and S do nothing here.", 1.5f);
    }

    /// <summary>He was above the limit `ago` s back; in a W rep only on his way forward.</summary>
    float? Strafing(float limit, float now) => LastFast(limit) is { } f && (!_fwd || _side > 0) ? now - f : null;

    string StartText => _fwd ? "W: walk forward. He comes in ahead: tap S, then shoot." : "Strafe (A-D). He comes in when you move.";
}
