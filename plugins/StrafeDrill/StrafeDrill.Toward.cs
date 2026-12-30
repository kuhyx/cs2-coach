// The bot off his crosshair, on the side he strafes toward (review 1798639088: in 4 of 5 stills with a key held he
// walked his crosshair onto the enemy, still 8 to 34 degrees off at the shot). After the opening's tap reps, about one
// rep in three (the gap is drawn, so it can't be counted out) has the bot standing TowardMinDeg to TowardMaxDeg off
// the crosshair on that side, at a place with floor and clear sight: a counter tap and the mouse win it, a release
// is "released", as is a shot from standing still without the tap
// (StrafeDrill.Peek.cs). No such place: a normal rep, its row "off_rep": "no_place". Never with another
// variant: no tap, W, close pistol, peeks or DM seed spot, nor a rep the self-test stages (it stages its own,
// StrafeDrill.TowardTest.cs). No HUD text of its own.
// Every row: "seen_off_deg" (crosshair to head, the first time the bot is in clear sight), "toward" (then: the held
// A/D key points to his side, at least OffMinDeg off; null: never in sight), "shot_off_deg" (at the first shot).
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class Tally
{
    /// <summary>Reps still to play before the next bot-off-crosshair one (kept over a hot reload).</summary>
    public int TowardWait { get; set; }
}

public sealed partial class StrafeDrill
{
    const float TowardMinDeg = 8f, TowardMaxDeg = 20f, OffMinDeg = 5f;
    const float TowardMinDist = 150f, TowardStepZ = 64f;  // no nearer; the floor this close to his height
    const int TowardTries = 6;  // angles tried for a place

    bool _towardRep;
    string? _offRep;  // "placed" | "no_place" | null
    double? _seenOff, _shotOff;
    bool? _toward;

    void ResetToward()
    {
        (_towardRep, _offRep, _seenOff, _shotOff, _toward) = (false, null, null, null, null);
        _testTowardRep = TestTowardHere();  // StrafeDrill.TowardTest.cs
        ResetWide();
    }

    bool TowardDue(Spot s) => !_tapRep && !_fwd && !s.ClosePistol && s.Peek == null && s.Seed == null
        && (_testTowardRep || _tally is { TowardWait: <= 0 } && !(_d.Test && (s.Dist >= LongDist || TestUnseen || _testBurst || TestFollowHere())));

    /// <summary>+1: A held (or, with both or none, he was last going left); -1: right.</summary>
    int StrafeSide() => (_keys & (PlayerButtons.Moveleft | PlayerButtons.Moveright)) switch
    {
        PlayerButtons.Moveleft => 1,
        PlayerButtons.Moveright => -1,
        _ => _side,
    };

    /// <summary>Show: a due rep moves the bot off the crosshair toward his strafe and keeps it standing.</summary>
    void TowardShow(CCSPlayerController bot, Spot s)
    {
        if (!TowardDue(s) || _d.Me() is not { } me) return;
        if ((WidePlace(me, s) ?? TowardPlace(me, s, StrafeSide(), TowardMinDeg, TowardMaxDeg)) is not { } at)  // StrafeDrill.Wide.cs
        {
            _offRep = "no_place";
            _d.Trace("toward: no place with clear sight, a normal rep");
            return;
        }
        (_towardRep, _offRep, _arrived, _walkOff) = (true, "placed", true, s.Walk);
        _offBand ??= Band(TowardMinDeg, TowardMaxDeg);  // StrafeDrill.Wide.cs
        var face = Seat.Facing(at, Los.Feet(me)!.Value);
        Game.Move(bot, new Pose(at.X, at.Y, at.Z, face[1], 0, 0, 0, 0));
    }

    /// <summary>The bot's feet: the spot's distance (short of a wall) along his view turned `min` to `max` degrees to `side` (+1 left).</summary>
    Vector3? TowardPlace(CCSPlayerController me, Spot s, int side, float min, float max)
    {
        if (side == 0 || s.Killer.Pos is not { Length: 3 } k || s.Me.Pos is not { Length: 3 } m) return null;
        if (me.PlayerPawn.Value is not { AbsOrigin: { } o } pawn) return null;
        var flat = MathF.Sqrt((k[0] - m[0]) * (k[0] - m[0]) + (k[1] - m[1]) * (k[1] - m[1]));
        var first = (float)_rng.NextDouble();
        for (var i = 0; i < TowardTries; i++)
        {
            var deg = min + (max - min) * ((first + (float)i / TowardTries) % 1f);
            var yaw = (pawn.EyeAngles.Y + side * deg) * MathF.PI / 180f;
            var d = TapReach(pawn, o, 0f, yaw, flat);
            if (d < TowardMinDist) continue;
            try
            {
                var p = new Vector3(o.X + MathF.Cos(yaw) * d, o.Y + MathF.Sin(yaw) * d, o.Z);
                if (Seat.Floor(p, pawn) is { } f && MathF.Abs(f.Z - o.Z) <= TowardStepZ
                    && Los.Clear(me, f with { Z = f.Z + Los.ChestZ }) == true) return f;
            }
            catch (Exception e)
            {
                _d.Trace($"toward: untraced ({e.GetType().Name})");
                return null;
            }
        }
        return null;
    }

    /// <summary>Degrees from his crosshair to the bot's head; `side`: +1 the bot is to his left, -1 to his right
    /// (0: within OffMinDeg sideways).</summary>
    static double? OffDeg(CCSPlayerController me, CCSPlayerController bot, out int side)
    {
        side = 0;
        if (me.PlayerPawn.Value is not { } pawn || Los.Feet(me) is not { } a || Los.Feet(bot) is not { } b) return null;
        var view = Seat.Dir(pawn.EyeAngles.X, pawn.EyeAngles.Y);
        var to = Vector3.Normalize(b - a);  // head and eye the same height over their feet
        var yaw = Math.IEEERemainder(Math.Atan2(to.Y, to.X) * 180 / Math.PI - pawn.EyeAngles.Y, 360);
        if (Math.Abs(yaw) >= OffMinDeg) side = Math.Sign(yaw);
        return Math.Round(Math.Acos(Math.Clamp(Vector3.Dot(view, to), -1f, 1f)) * 180 / Math.PI, 1);
    }

    /// <summary>Look, the bot in clear sight: the first time, where he is.</summary>
    void TowardSeen(CCSPlayerController me, CCSPlayerController bot)
    {
        if (_seenOff != null || OffDeg(me, bot, out var side) is not { } off) return;
        _seenOff = off;
        _toward = side != 0 && (_keys & WayKey(side)) != 0 && !_fwd;
    }

    void TowardShot(CCSPlayerController me) => _shotOff = _d.Bot() is { } bot ? OffDeg(me, bot, out _) : null;

    /// <summary>The rep row's fields; the gap to the next such rep counts down (a placed one draws a new gap, mean 2).</summary>
    IEnumerable<KeyValuePair<string, object?>> TowardRow()
    {
        if (!_tapRep && _tally != null)
            _tally.TowardWait = _towardRep ? (_d.Test ? 2 : _rng.Next(1, 4)) : _tally.TowardWait - 1;
        return new Dictionary<string, object?> { ["seen_off_deg"] = _seenOff, ["shot_off_deg"] = _shotOff, ["toward"] = _toward, ["off_rep"] = _offRep, ["wide"] = _wide, ["wide_side"] = _wideSide, ["off_band"] = _offBand };
    }
}
