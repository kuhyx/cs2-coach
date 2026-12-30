// The taps open with tap-and-click reps (review 1797861631: his last tap came on average 484 ms before the shot;
// finding and aiming at the bot was mixed into the same moment as learning the stop). A session's first reps
// are at one mid-range spot (no seed, peeks or close pistol spot; the one nearest TapMidDist) with its one gun.
// While he strafes, the bot comes standing on his crosshair line (head at the crosshair, at the spot's distance),
// held there every tick until his first shot, with a knife only and frozen, so it never shoots: he only taps the
// other key and clicks. The task sentence is "Tap, click"; the result is the usual one sentence (COUNTER 85 ms,
// RELEASED, MOVING +12 u/s). The rep ends at his first shot (result "shot", or "moving" as always). Its row has
// kind "tap": coach.strafetaps keeps it out of the gate (strafeseed.score), and Tally.Record never sees it, so it
// adds no spot weight and no rep to the laps. Then the normal mixed spots begin.
// They end when they are clean, not after 10 (idea 1798641538-4: his DM clicks still came 37 to 110 ms after the key
// came up): once TapNeed of the last TapWindow are COUNTER (so TapWindow reps at least), at most TapMax. The last one's
// row has "tap_end": "clean" or "cap" (after a cap they come back in blocks, StrafeDrill.TapBack.cs). The count, the
// window and the end are kept over a hot reload; a state saved before this rule (no window) with TapWindow reps had
// ended its opening. The tick stays on: these reps never reach Tally.Record, which counts for it. Self-test: a
// TestTapWindow/Need/Max opening played twice, first releasing with no tap (it ends at the cap), then tapping (it ends
// clean).
// A wall nearer than the spot's distance along his view: the bot stands TapBackU short of it (a solid trace), so he sees it.
// But never in his face (idea 1798650060-0: at a 508 u spot a pillar beside him crossed his crosshair whenever he
// strafed left; TapPin pulled the bot to 40 u short of it, in his face in 11 of the 17 reps looked at, and the knife
// killed him twice, as Engage let the bot go). Now one method, TapPlace, says where the bot of a tap rep stands,
// and it says "nowhere" when the wall leaves less than TapMinDist (or the spot's own distance, if that is less).
// Then, before he shows, TapHold looks again every 0.2 s, at most TapHoldS: after that he comes at the killer's own place, so
// looking at a wall for good still ends the rep (his shot or the fight's clock). Once he shows, he stays at his last good place
// until there is room again. Engage leaves a tap rep alone: bot_stop stays 1, so he never walks or stabs. Its row:
// "tap_dist" (the nearest he stood until the first shot, flat), "tap_wait_s" (how long a wall held him back; null: none)
// and "tap_wall" (a wall came into the crosshair after he showed). Self-test: StrafeDrill.TapTest.cs.
// Self-test: the bot playing me clicks TestTapFireS after its tap (TestTapFire), its own AI rarely fired at him.
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace StrafeDrill;

public sealed partial class Tally
{
    /// <summary>Tap-and-click reps played this session (kept over a hot reload).</summary>
    public int TapReps { get; set; }

    /// <summary>How the opening ended: "clean", "cap", "time" (StrafeDrill.Opening.cs); null: still on (kept over a hot reload).</summary>
    public string? TapEnd { get; private set; }

    /// <summary>Self-test: the opening was started over once (kept over a hot reload).</summary>
    public bool TapRetried { get; private set; }

    List<bool> _tapLast = new();  // the last `window` tap reps: was it a COUNTER

    public int TapCounters => _tapLast.Count(c => c);

    /// <summary>A tap rep ended: the opening is over once `need` of the last `window` were COUNTERs, or at `max`.</summary>
    public void TapPlayed(bool counter, int window, int need, int max)
    {
        TapReps++;
        TapSeen(counter, window);
        TapEnd = TapReps >= window && TapCounters >= need ? "clean" : TapReps >= max ? "cap" : null;
    }

    void TapSeen(bool counter, int window)
    {
        _tapLast.Add(counter);
        if (_tapLast.Count > window) _tapLast.RemoveAt(0);
    }

    /// <summary>Self-test: the opening from the start again, to show its other end.</summary>
    public void TapRetry()
    {
        (TapReps, TapEnd, TapRetried) = (0, null, true);
        _tapLast.Clear();
    }

    /// <summary>Load: `window` is TapWindow, the reps after which the old fixed opening had ended.</summary>
    void TapLoad(Saved k, int window)
    {
        (TapReps, TapRetried, TapBack) = (k.TapReps, k.TapRetried, k.TapBack);  // TapBack: StrafeDrill.TapBack.cs
        _tapLast = k.TapLast?.ToList() ?? new();
        Before = k.Before;  // StrafeDrill.Opening.cs
        TapEnd = k.TapEnd ?? (k.TapLast == null && k.TapReps >= window ? "clean" : null);
    }
}

public sealed partial class StrafeDrill
{
    public const int TapWindow = 10, TapNeed = 8, TapMax = 25;          // clean: TapNeed COUNTERs in the last TapWindow
    const int TestTapWindow = 3, TestTapNeed = 2, TestTapMax = 4;       // self-test: fewer
    const int TestTapAgainMax = 12;    // its second opening: a stop just as it flips sides is no COUNTER, twice in 4 reps now and then
    const float TapMidDist = 575f;     // mid-range: between a close spot (300) and a long one (LongDist)
    const float TapSlackZ = 32f;
    const float TapBackU = 40f;        // the bot stands this far short of the first wall his view meets
    const float TapMinDist = 300f;     // the bot never stands nearer (a nearer spot: never nearer than the spot)
    const float TapHoldS = 3f;         // a wall holds him back this long at most
    static readonly TraceOptions TapSolid = new() { InteractsWith = Contents.Solid };

    bool _tapRep;  // this rep is a tap-and-click rep
    float? _tapHeldAt, _tapDist;  // a wall first held the bot back; the nearest he stood
    bool _tapWall;  // a wall came into the crosshair after he showed

    (int Window, int Need, int Max) TapRule => _d.Test ? (TestTapWindow, TestTapNeed, _tally is { TapRetried: true } ? TestTapAgainMax : TestTapMax) : (TapWindow, TapNeed, TapMax);

    /// <summary>Self-test, the first opening (and the first block that comes back): the bot playing me releases, no tap, so it ends at the cap.</summary>
    bool TestNoTap => _d.Test && _tapRep && (_tally is { TapRetried: false } || TestBackNoTap);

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

    /// <summary>StartRep: a tap rep while the opening is on, or a block of them after it (StrafeDrill.TapBack.cs), at its spot.</summary>
    void TapStart()
    {
        OpeningSay();  // once a day (StrafeDrill.Opening.cs)
        _tapRep = _tapWall = false;
        _tapHeldAt = _tapDist = null;
        if (TapNext() is not { } i) return;
        _tapRep = true;
        _tally!.Go(i);
    }

    /// <summary>The spot of the next rep if that is a tap rep, else null; the pause before it asks too (StrafeDrill.Rhythm.cs),
    /// and a block that is due starts with the first who asks.</summary>
    int? TapNext()
    {
        if (_tally == null || _d.Session is not { } se || TapSpot(se.Spots) is not (>= 0 and var i)) return null;
        return TapBackStart(se, i) || _tally.TapEnd == null ? i : null;
    }

    /// <summary>He is due: true while a wall in the crosshair holds him back (the next look in 0.2 s).</summary>
    bool TapHold(float now)
    {
        if (!_tapRep || _d.Me() is not { } me || TapPlace(me) != null || now - (_tapHeldAt ??= now) >= TapHoldS) return false;
        _appearAt = now + 0.2f;
        _stillAt = null;  // he strafes: not parked
        return true;
    }

    /// <summary>Show: the bot holds a knife only, frozen on his crosshair line (a wall there: at the killer's place); no walk in.</summary>
    void TapShow(CCSPlayerController bot)
    {
        if (!_tapRep) return;
        bot.RemoveWeapons();
        bot.GiveNamedItem("weapon_knife");
        _arrived = true;
        Game.Freeze(bot, true);
        if (Current is { } s) Game.Place(bot, s.Killer);
        if (_d.Me() is { } me) TapPin(me, bot);
    }

    /// <summary>Every tick of a tap rep until his first shot: the bot at TapPlace; no room there: he stays.</summary>
    void TapPin(CCSPlayerController me, CCSPlayerController bot)
    {
        if (!_tapRep || _speed != null) return;
        if (TapPlace(me) is { } at) Game.Move(bot, at);
        else _tapWall = true;
        if (Los.Feet(me) is { } a && Los.Feet(bot) is { } b)
            _tapDist = MathF.Min(_tapDist ?? float.MaxValue, MathF.Sqrt((a.X - b.X) * (a.X - b.X) + (a.Y - b.Y) * (a.Y - b.Y)));
    }

    /// <summary>Where a tap rep's bot stands: on his crosshair line at the spot's distance (TapReach: short of a
    /// nearer wall), his head on the crosshair (within TapSlackZ of the killer's height), facing him. Null: the wall
    /// leaves less than TapMinDist.</summary>
    Pose? TapPlace(CCSPlayerController me)
    {
        if (Current is not { Killer.Pos: { Length: 3 } k, Me.Pos: { Length: 3 } m }) return null;
        if (me.PlayerPawn.Value is not { AbsOrigin: { } o } pawn) return null;
        var (pitch, yaw) = (pawn.EyeAngles.X * MathF.PI / 180f, pawn.EyeAngles.Y * MathF.PI / 180f);
        var far = MathF.Sqrt((k[0] - m[0]) * (k[0] - m[0]) + (k[1] - m[1]) * (k[1] - m[1]));
        float Z(float at) => Math.Clamp(o.Z - MathF.Tan(pitch) * at, k[2] - TapSlackZ, k[2] + TapSlackZ);
        var d = TapReach(pawn, o, MathF.Atan2(o.Z - Z(far), far), yaw, far);  // to his head there: a look at the floor is no wall
        if (d < MathF.Min(TapMinDist, far)) return null;
        return new Pose(o.X + MathF.Cos(yaw) * d, o.Y + MathF.Sin(yaw) * d, Z(d), pawn.EyeAngles.Y + 180f, 0, 0, 0, 0);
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

    /// <summary>The rep row: a tap rep is counted here (`counter`: it was a COUNTER); "tap_end" on the last one; where the bot stood.</summary>
    Dictionary<string, object?> TapRow(bool counter)
    {
        if (!_tapRep || _tally == null) return new() { ["tap_before"] = _tally?.Before };
        if (_backRep) return new(TapBackRow(counter).Concat(TapStood()));
        var (window, need, max) = TapRule;
        _tally.TapPlayed(counter, window, need, max);
        OpeningHalf();
        return new(TapStood()) { ["tap_end"] = _tally.TapEnd };
    }

    /// <summary>Where a tap rep's bot stood, how long a wall held him back, and a wall after he showed.</summary>
    Dictionary<string, object?> TapStood() => new()
    {
        ["tap_dist"] = _tapDist is { } d ? Math.Round(d) : null,
        ["tap_wait_s"] = _shownAt - _tapHeldAt is { } w ? Math.Round(w, 2) : null, ["tap_wall"] = _tapWall,
        ["tap_before"] = _tally?.Before,
    };

    /// <summary>EndRep, in place of Tally.Record: a tap rep only counts in the opening; after its last the
    /// mixed spots are drawn by weight.</summary>
    bool TapRecord()
    {
        if (!_tapRep || _tally == null) return false;
        OpeningKeep();
        if (_backRep) TapBackRecord();
        if (_backRep || _tally.TapEnd is not { } end) return true;
        _d.Console($"tap and click: {_tally.TapReps} reps, {_tally.TapCounters} of the last {TapRule.Window} COUNTER" +
                   (end == "cap" ? " (the most it asks)" : end == "time" ? " (half of a short session, the rest next time today)" : "") + ", now the mixed spots");
        if (_d.Test && end == "cap" && !_tally.TapRetried)
        {
            _tally.TapRetry();  // self-test: once more, tapping, for the clean end
            return true;
        }
        _tally.Skip();
        _tally.TowardWait = _d.Test ? 0 : _rng.Next(0, 3);  // the first bot off the crosshair: not at a countable rep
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
            || t - at < TestTapFireS || Game.Speed(me) > s.Limit || TestWaitWall()) return;
        _testTapFired = _repStart;
        _d.Trace("test: a tap or toward rep, the bot playing me clicks");
        var e = new EventWeaponFire(true) { Weapon = s.Me.Weapon };
        e.Userid = me;
        e.FireEvent(false);
    }
}
