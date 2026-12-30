// The taps open with tap-and-click reps (review 1797861631: his last tap came on average 484 ms before the shot;
// finding and aiming at the bot was mixed into the same moment as learning the stop). A session's first TapN reps
// are at one mid-range spot (no seed, peeks or close pistol spot; the one nearest TapMidDist) with its one gun.
// While he strafes, the bot comes standing on his crosshair line (head at the crosshair, at the spot's distance),
// held there every tick until his first shot, with a knife only and frozen, so it never shoots: he only taps the
// other key and clicks. The task sentence is "Tap, click"; the result is the usual one sentence (COUNTER 85 ms,
// RELEASED, MOVING +12 u/s). The rep ends at his first shot (result "shot", or "moving" as always). Its row has
// kind "tap": coach.strafetaps keeps it out of the gate (strafeseed.score), and Tally.Record never sees it, so it
// adds no spot weight and no rep to the laps. Then the normal mixed spots begin. Self-test: TestTapN reps.
// A wall nearer than the spot's distance along his view: the bot stands TapBackU short of it (a solid trace), so he sees it.
// Self-test: the bot playing me clicks TestTapFireS after its tap (TestTapFire), its own AI rarely fired at him.
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace StrafeDrill;

public sealed partial class Tally
{
    /// <summary>Tap-and-click reps played this session (kept over a hot reload).</summary>
    public int TapReps { get; set; }
}

public sealed partial class StrafeDrill
{
    const int TapN = 10, TestTapN = 3;  // the opening's tap-and-click reps (self-test: fewer)
    const float TapMidDist = 575f;     // mid-range: between a close spot (300) and a long one (LongDist)
    const float TapSlackZ = 32f;
    const float TapBackU = 40f;        // the bot stands this far short of the first wall his view meets
    static readonly TraceOptions TapSolid = new() { InteractsWith = Contents.Solid };

    bool _tapRep;  // this rep is a tap-and-click rep

    int TapCount => _d.Test ? TestTapN : TapN;

    /// <summary>The opening's spot: no seed, peeks or close pistol spot, the nearest to TapMidDist; -1: none.</summary>
    static int TapSpot(List<Spot> spots)
    {
        var best = -1;
        for (var i = 0; i < spots.Count; i++)
        {
            var s = spots[i];
            if (s.Seed != null || s.Peek != null || s.ClosePistol || s.Killer.Pos is not { Length: 3 }) continue;
            if (best < 0 || MathF.Abs(s.Dist - TapMidDist) < MathF.Abs(spots[best].Dist - TapMidDist)) best = i;
        }
        return best;
    }

    /// <summary>StartRep: a tap rep while the opening has reps left, at its spot.</summary>
    void TapStart()
    {
        _tapRep = false;
        if (_tally == null || _d.Session is not { } se || _tally.TapReps >= TapCount || TapSpot(se.Spots) is not (>= 0 and var i)) return;
        _tapRep = true;
        _tally.Go(i);
    }

    /// <summary>Show: the bot holds a knife only, frozen on his crosshair line; no walk in.</summary>
    void TapShow(CCSPlayerController bot)
    {
        if (!_tapRep) return;
        bot.RemoveWeapons();
        bot.GiveNamedItem("weapon_knife");
        _arrived = true;
        Game.Freeze(bot, true);
        if (_d.Me() is { } me) TapPin(me, bot);
    }

    /// <summary>Every tick of a tap rep until his first shot: the bot on his crosshair line at the spot's
    /// distance, his head on the crosshair (within TapSlackZ of the killer's height), facing him.</summary>
    void TapPin(CCSPlayerController me, CCSPlayerController bot)
    {
        if (!_tapRep || _speed != null || Current is not { Killer.Pos: { Length: 3 } k, Me.Pos: { Length: 3 } m }) return;
        if (me.PlayerPawn.Value is not { AbsOrigin: { } o } pawn) return;
        var (pitch, yaw) = (pawn.EyeAngles.X * MathF.PI / 180f, pawn.EyeAngles.Y * MathF.PI / 180f);
        var d = TapReach(pawn, o, pitch, yaw, MathF.Sqrt((k[0] - m[0]) * (k[0] - m[0]) + (k[1] - m[1]) * (k[1] - m[1])));
        var z = Math.Clamp(o.Z - MathF.Tan(pitch) * d, k[2] - TapSlackZ, k[2] + TapSlackZ);
        Game.Move(bot, new Pose(o.X + MathF.Cos(yaw) * d, o.Y + MathF.Sin(yaw) * d, z, pawn.EyeAngles.Y + 180f, 0, 0, 0, 0));
    }

    /// <summary>The flat distance along his view to put the bot at: `d`, or TapBackU short of a nearer wall.</summary>
    static float TapReach(CCSPlayerPawn pawn, Vector o, float pitch, float yaw, float d)
    {
        try
        {
            var flat = MathF.Max(MathF.Cos(pitch), 0.05f);
            var far = d / flat;
            var eye = new Vector(o.X, o.Y, o.Z + Los.EyeZ);
            var end = new Vector(eye.X + MathF.Cos(yaw) * d, eye.Y + MathF.Sin(yaw) * d, eye.Z - MathF.Sin(pitch) * far);
            var r = Trace.TraceEndShape(eye, end, pawn, TapSolid);
            return r.Fraction >= 0.99f ? d : MathF.Max(0f, far * r.Fraction - TapBackU) * flat;
        }
        catch (Exception)
        {
            return d;
        }
    }

    /// <summary>OnFire, a first shot not on the move: a tap rep ends there.</summary>
    bool TapShot()
    {
        if (!_tapRep) return false;
        EndRep("shot");
        return true;
    }

    /// <summary>EndRep, in place of Tally.Record: a tap rep only counts in the opening; after its last the
    /// mixed spots are drawn by weight.</summary>
    bool TapRecord()
    {
        if (!_tapRep || _tally == null) return false;
        if (++_tally.TapReps < TapCount) return true;
        _tally.Skip();
        _tally.TowardWait = _d.Test ? 0 : _rng.Next(0, 3);  // the first bot off the crosshair: not at a countable rep
        _d.Console($"tap and click: {TapCount} reps done, now the mixed spots");
        return true;
    }

    string TapTask => "Tap, click";

    const float TestTapFireS = 0.1f;  // self-test: the click, this long after its tap began (within CounterS)
    float _testTapFired = -1f;

    /// <summary>Self-test, a tap rep: the bot playing me rarely fired at the pinned bot by its own AI (its first
    /// e2e runs: timeout_unseen, no shot), so once its tap is done and it is under the limit, it clicks: one shot in
    /// its name (a weapon_fire event, as TestFire).</summary>
    void TestTapFire(CCSPlayerController me, Spot s, float t)
    {
        if (!_d.Test || !(_tapRep || _towardRep) || _speed != null || _testTapFired == _repStart || _testStopAt is not { } at
            || t - at < TestTapFireS || Game.Speed(me) > s.Limit) return;
        _testTapFired = _repStart;
        _d.Trace("test: a tap or toward rep, the bot playing me clicks");
        var e = new EventWeaponFire(true) { Weapon = s.Me.Weapon };
        e.Userid = me;
        e.FireEvent(false);
    }
}
