// PeekReplay: a no-hit spray ends the rep, idea 1797596495-0 (review 1797596495: reps of 15, 13 and 7
// shots with no hit, one 10.6 s long; at 1 HP a long spray only teaches him to keep holding mouse1).
// In the fight, once he has fired SprayFar bullets with no hit on the bot while it is more than SprayFarU
// away (SprayNear when it is closer), the rep ends as "spray_miss": a loss (Progress.Record), the
// distance at that shot in the row ("dist", logged at his every shot), and the flash says "BURST 2-3,
// then reset". Not for a bolt-action rifle (AWP, Scout): a shot every 1.2 s or more is no spray.
// Only bullets at the killer count, idea 1797866339-2 (review 1797866339: a spray_miss with 0 damage, the first
// shot 1.3 s before the AWP showed, the second enemy shot dead meanwhile): none fired before his first sight of the
// killer's head (PeekReplay.Sight.cs), and the count starts over when the other bot dies (PeekReplay.Other.cs). The
// row: "killer_bullets", the count.
// Self-test: once the pushed rep is done (PeekReplay.Stop.cs), the bot playing me's hits on the bot are
// not told until a rep ended spray_miss (one of its own may come first), so the e2e sees one; on that
// rep the bot has TestSprayHp, so a kill can't end it first (its first hit, hidden, was then told head).
// Then the same for that spot's next reps, until 2 losses in a row there brought its hints
// (PeekReplay.Hint.cs); none after.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float SprayFarU = 900f;  // farther than this: SprayFar bullets with no hit end the rep
    const int SprayFar = 5;
    const int SprayNear = 8;       // closer
    const string SprayMiss = "spray_miss";
    const int TestSprayHp = 5000;  // self-test: the bot's HP on the spray rep (8 helmet headshots are ~900)

    float? _dist;                  // him to the bot at his last shot of the rep (units)
    float? _distPrev;              // the same at the shot before it (a bot past SprayFarU mid-spray ends on 6 or 7)
    int _killerBullets;            // his shots since the killer showed (and since the other bot died)
    bool _testSpray;               // self-test: this rep's hits are not told (the pistol rep's too)
    int _testSprayed = -1;         // self-test: the spot whose rep ended spray_miss
    bool _testHinted;              // self-test: the spray_miss spot had its hints

    void ResetSpray(CCSPlayerController bot)
    {
        _dist = _distPrev = null;
        _killerBullets = 0;
        _testHinted |= _testSprayed >= 0 && _progress?.Hints[_testSprayed] > 0;
        _testSpray = ResetPistol() || (_d.Test && !TestAfk && !_testPush && !_testHinted && (_testSprayed < 0 || _testSprayed == _progress?.Current));
        if (!_testSpray || bot.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = TestSprayHp;  // self-test: no kill before the spray's last bullet (or the pistol rep's 2nd)
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
    }

    /// <summary>The bullets with no hit that end a rep at this distance.</summary>
    public static int SprayBullets(float dist) => dist > SprayFarU ? SprayFar : SprayNear;

    /// <summary>His shot (OnFire): true if it is the last of a no-hit spray (the rep ends).</summary>
    bool Sprayed(CCSPlayerController me, string weapon)
    {
        if (me.PlayerPawn.Value?.AbsOrigin is not { } a || _d.Bot()?.PlayerPawn.Value?.AbsOrigin is not { } b) return false;
        var d = MathF.Sqrt((a.X - b.X) * (a.X - b.X) + (a.Y - b.Y) * (a.Y - b.Y) + (a.Z - b.Z) * (a.Z - b.Z));
        (_distPrev, _dist) = (_dist, d);
        if (_sightGt != null && !AtOtherMan) _killerBullets++;  // a shot before the killer showed (Sight.cs) or at the other man is not at him
        if (!_d.On("spray") || _phase != Phase.Fight || AtOtherMan || _myHits > 0 || weapon.Contains("awp") || weapon.Contains("ssg08") || TestMiss || _killerBullets < SprayBullets(d)) return false;
        _d.Trace($"spray: {_killerBullets} bullets, no hit, at {d:0} u: the rep ends");
        if (_d.Test) _testSprayed = _progress!.Current;  // self-test: its next reps too, until its hints
        return true;
    }

    /// <summary>Self-test: a hit not told this rep (the spray rep).</summary>
    bool TestNoHit()
    {
        if (!_testSpray && !TestMiss) return false;  // the staged miss rep's too (PeekReplay.Miss.cs)
        _d.Trace("self-test: this hit is not told (a spray with no hit)");
        return true;
    }

    /// <summary>The row's spray field.</summary>
    Dictionary<string, object?> SprayRow()
    {
        var row = new Dictionary<string, object?> { ["dist"] = _dist is { } d ? Math.Round(d, 1) : null, ["dist_prev"] = _distPrev is { } q ? Math.Round(q, 1) : null, ["killer_bullets"] = _killerBullets };
        PistolRow(row);  // PeekReplay.Pistol.cs
        return row;
    }

    /// <summary>The flash's line for a spray_miss.</summary>
    string SprayText() => $"\n{_killerBullets} bullets, no hit at {_dist:0} u";
}
