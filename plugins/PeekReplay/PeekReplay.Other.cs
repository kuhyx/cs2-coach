// PeekReplay: two enemies, idea 1797709033580-0 (round review 1797709033580, Mirage round 4: 23.5 deg off the killer;
// round 1: "2 enemies in front of me"). A spot with "other" (coach.peekother: the second enemy nearest his
// crosshair in the match) gets a second T bot (OtherReady, before Place) that walks that path on the replay clock and
// holds its fire until OtherHoldS after the killer's reaction once the fight starts; spots without one have it dead.
// He may shoot either man first (kuhy, 2027-01-02: "what am i supposed to IGNORE THE OPPONENT"): a shot at the other one
// never ends the rep or keeps a win from counting, his bullets at him are no spray, pistol spam or miss (AtOtherMan), and
// a win after fighting him is never slow (OtherFight). The rep is won when the killer dies. Every row: "other" (a two-bot rep), "first_target"
// (killer / other / null), "killer_off_deg" (his crosshair off the killer at the killer's first shot), "other_first" and
// "other_early". Self-test: once the stayed-after-miss rep is done (Miss.cs), reps have an other bot on the killer's own
// path OtherLagS behind, until one logged his first target and, in a later one, the other bot, slain on its first tick
// before the killer showed, logged "other_early" ("test_other", TestCovered; the first part lasts until a hit on the killer settled the in-line one, Line.cs).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float OtherHoldS = 0.6f;   // the other bot holds its fire this long after the killer's reaction
    const float OtherLagS = 1.5f;    // self-test: the other bot is where the killer was this much earlier
    List<float[]>? _otherPath;       // this rep's other bot path (null: one bot)
    bool _otherFirst;                // the other bot died first, with the killer already there
    bool _otherEarly;                // it died first, before the killer was there: the win counts
    string? _firstTarget;            // his first shot's target: "killer" or "other"
    double? _killerOffDeg;           // his crosshair off the killer at the killer's first shot
    float? _fightAt;
    int _otherAsks;
    bool _testOthered;               // self-test: a two-bot rep logged his first target

    bool _testEarlied;               // self-test: a rep logged other_early

    bool TestOther => _d.Test && _testStayed && !(_testOthered && _testEarlied);

    CCSPlayerController? OtherBot() => Utilities.GetPlayers().FirstOrDefault(p =>
        p.IsValid && p.IsBot && !p.IsHLTV && p.Team != CsTeam.CounterTerrorist && p.Index != _d.Bot()?.Index);

    /// <summary>The spot's rep has a second enemy (self-test: the staged one).</summary>
    bool TwoBot(Spot s) => _d.Test ? TestOther : s.Other is { Count: > 1 } && _d.On("second_enemy");

    /// <summary>StartRep, before Place: the other bot in and alive for a two-bot spot, dead for the others.</summary>
    bool OtherReady(Spot s)
    {
        var o = OtherBot();
        if (!TwoBot(s))
        {
            if (o is { PawnIsAlive: true }) o.PlayerPawn.Value?.CommitSuicide(false, true);  // outside a rep: OnDeath ignores it
            return true;
        }
        if (o == null)
        {
            if (_otherAsks++ > 5) return true;  // no second bot comes: the rep with one
            Server.ExecuteCommand(_d.Test ? "bot_add_t" : "bot_quota 2");
            Later(1f);
            return false;
        }
        _otherAsks = 0;
        if (o.Team != CsTeam.Terrorist) o.ChangeTeam(CsTeam.Terrorist);
        if (o.PawnIsAlive) return true;
        o.Respawn();
        Later(0.3f);
        return false;
    }

    /// <summary>ResetDuel (Place): this rep's other state, and the other bot at its path's start.</summary>
    void PlaceOther()
    {
        _otherFirst = _otherEarly = false;
        _firstTarget = null;
        _killerOffDeg = null;
        _fightAt = null;
        _otherPath = null;
        _twoHud = null;  // PeekReplay.Side.cs
        if (Current is not { } s) return;
        _otherPath = OtherPath(s);
        if (_otherPath == null || OtherBot() is not { PawnIsAlive: true } o) return;
        Game.Equip(o, Game.Sturdy(s.Killer));
        Game.Move(o, Path16.At(_otherPath, s.Start));
    }

    /// <summary>Every tick of a rep (BotSaw): the other bot on its path in Replay, its fire held early in the fight.</summary>
    void OtherTick(float now)
    {
        if (_otherPath is not { } p || Current is not { } s || OtherBot() is not { PawnIsAlive: true } o) return;
        if (_phase == Phase.Replay) SideSaid();  // before the self-test's slay: that rep is a two-bot one too
        if (_d.Test && _testOthered && !_testEarlied && _phase == Phase.Replay && !KillerThere)
        {
            o.PlayerPawn.Value?.CommitSuicide(false, true);  // self-test: the other one dies first
            return;
        }
        if (_phase == Phase.Replay) Game.Move(o, Path16.At(p, PathT(s, now)));
        else _fightAt ??= now;
        if (now > _fightAt + _timing.ReactS + OtherHoldS || o.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value is not { IsValid: true } w) return;
        w.NextPrimaryAttackTick = Server.TickCount + (int)(0.2f / Server.TickInterval);
        Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_nNextPrimaryAttackTick");
    }

    /// <summary>The killer's first shot (BotFired): his crosshair off the killer then.</summary>
    void KillerShot() => _killerOffDeg ??= OffDeg(_d.Me(), _d.Bot());

    /// <summary>His crosshair is nearer the living other man than the killer: a shot now is at him.</summary>
    bool AtOtherMan => _otherPath != null && !_d.Test && OtherBot() is { PawnIsAlive: true } o && _d.Me() is { } me && OffDeg(me, o) < OffDeg(me, _d.Bot());

    /// <summary>He fought the other man first: his first shot went there, or the other one died with the killer there.</summary>
    bool OtherFight => FirstAtOther || _otherFirst;

    /// <summary>His shot (ShotEnds): the first one of a two-bot rep names his target (the row's first_target).</summary>
    void PickTarget(CCSPlayerController me)
    {
        if (_shotAt.Count != 1 || _otherPath == null || OtherBot() is not { PawnIsAlive: true } o || _d.Bot() is not { } k) return;
        _firstTarget = LineTarget(me, o, k);  // PeekReplay.Line.cs
        _d.Trace($"first target: {_firstTarget}");
    }

    /// <summary>He has seen the killer's head, or the killer has spotted him, this rep.</summary>
    bool KillerThere => _sightGt != null || _botSawGt != null;

    /// <summary>OnDeath: the other bot died, the rep goes on, a win still counts.</summary>
    bool OtherDied(EventPlayerDeath e)
    {
        if (OtherBot() is not { } o || e.Userid?.Index != o.Index) return false;
        if (_otherPath == null) return true;  // a suicide on a one-bot spot is no "first"
        _otherFirst |= KillerThere;
        _otherEarly |= !KillerThere;
        _killerBullets = 0;  // the bullets so far were at him (PeekReplay.Spray.cs)
        return true;
    }

    /// <summary>The degrees between his view and the line to the target (null: no pawn).</summary>
    static double? OffDeg(CCSPlayerController? me, CCSPlayerController? target)
    {
        if (me?.PlayerPawn.Value is not { AbsOrigin: { } a } pawn || target?.PlayerPawn.Value?.AbsOrigin is not { } b) return null;
        double p = pawn.EyeAngles.X * Math.PI / 180, y = pawn.EyeAngles.Y * Math.PI / 180;
        double dx = b.X - a.X, dy = b.Y - a.Y, dz = b.Z - a.Z, n = Math.Sqrt(dx * dx + dy * dy + dz * dz);
        if (n < 1) return null;
        var dot = (Math.Cos(p) * (Math.Cos(y) * dx + Math.Sin(y) * dy) - Math.Sin(p) * dz) / n;
        return Math.Round(Math.Acos(Math.Clamp(dot, -1, 1)) * 180 / Math.PI, 1);
    }

    /// <summary>The row's other fields (DuelRow).</summary>
    void OtherRow(Dictionary<string, object?> row)
    {
        row["other"] = _otherPath != null;
        row["first_target"] = _firstTarget;
        row["killer_off_deg"] = _killerOffDeg;
        row["other_first"] = _otherFirst;
        row["other_early"] = _otherEarly;
        SideRow(row);
        if (!_d.Test) return;
        row["test_other"] = _otherPath != null;
        _testOthered |= _otherPath != null && _firstTarget != null && _testLineRan;  // Line.cs
        _testEarlied |= _otherEarly;
    }
}
