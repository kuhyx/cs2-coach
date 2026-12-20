// PeekReplay: a Prep phase before the replay on nade spots, idea 1797709033594-0 (round review 1797709033594,
// round 17: he died with a flashbang he never threw, the fifth review with unused utility: rounds 5, 9, 18, 20, 17).
// Builds on 577's nade spots (PeekReplay.Nades.cs: NadeSpot, _thrownGt, _rifleGt, throw_rearm_s). On a nade spot the
// rep opens in Prep: the killer is held at his path's start (RepSince: the path clock waits, Jitter.cs) and never
// engages, until his throw (577's Thrown) starts the replay. Seen by the bot before a throw, or PrepMaxS with none,
// ends the rep "no_util": a loss (Loss, Miss.cs), told "NO UTIL: throw it from cover first". After the throw the
// gun lock applies as before (Gun.cs). A win counts only if the rifle was up before the bot saw him (PrepClean, in
// NadeClean), else "WON, rifle not out when he saw you"; a loss so is "RIFLE NOT OUT when he saw you".
// Every row: "prep" (a Prep rep), "prep_s" (its length), "throw_to_peek_s" (the throw to his first sight of the bot;
// 577's "throw_to_contact_s" is to the bot's of him), "rifle_before_seen". 577's "throw_rearm_s" is the throw to the
// rifle (swap_s), "nade_used"/"nade_kind" the throw. Self-test: the first staged nade rep throws nothing and ends
// no_util ("test_dry"); the next throws (TestFlash).
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string NoUtil = "no_util";
    const float PrepMaxS = 4f;   // Prep with no throw this long: no_util
    bool _testDried;             // self-test: a staged nade rep ended no_util

    bool PrepRep => Current is { } s && NadeSpot(s);

    /// <summary>The Prep's length so far: the path clock starts after it.</summary>
    float PrepS(float now) => PrepRep ? Math.Clamp((_thrownGt ?? now) - _repStart, 0f, PrepMaxS) : 0f;

    /// <summary>Seconds into the replay (the rep less its Prep): the killer's path and the timeout run on it.</summary>
    float RepSince(float now) => now - _repStart - PrepS(now) - CheckS(now);

    bool RifleFirst => _rifleGt is { } r && (_botSawGt is not { } c || r <= c);

    /// <summary>A win counts: no Prep rep, or thrown and the rifle up before the bot saw him.</summary>
    bool PrepClean => !PrepRep || _thrownGt != null && RifleFirst;

    /// <summary>Every tick of a rep (Stayed, Miss.cs): true while in Prep (the killer held), or it ended no_util.</summary>
    bool Prepping(CCSPlayerController me, CCSPlayerController bot, float now)
    {
        if (_phase != Phase.Replay || !PrepRep || _thrownGt != null || Current is not { } s) return false;
        if (!_d.Test) BotSaw(me, bot, now);  // the self-test's bots may see each other at the start
        _engageAt = null;  // his shots in Prep don't call the killer
        if (_botSawGt == null && now - _repStart < PrepMaxS)
        {
            Game.Move(bot, KillerAt(s, now));
            return true;
        }
        _d.Trace(_botSawGt != null ? "no util: seen with nothing thrown" : $"no util: {PrepMaxS} s with nothing thrown");
        _testDried |= _d.Test;
        EndRep(NoUtil);
        return true;
    }

    /// <summary>Self-test: the first staged nade rep throws nothing (GiveNades skips TestFlash).</summary>
    bool TestDry => !_testDried;

    /// <summary>Told: the result line's word for no_util or the rifle late (null: NadeTold's, Told's own).</summary>
    string? PrepTold(string result) => result == NoUtil ? "NO UTIL: throw it from cover first"
        : !PrepRep || _thrownGt == null || RifleFirst ? null
        : result == "won" ? "WON, rifle not out when he saw you: not counted"
        : result == "lost" ? "RIFLE NOT OUT when he saw you" : null;

    /// <summary>The row's Prep fields (in NadeRow).</summary>
    void PrepRow(Dictionary<string, object?> row, float now)
    {
        var prep = PrepRep;
        row["prep"] = prep;
        row["prep_s"] = prep ? Math.Round(PrepS(now), 2) : null;
        row["throw_to_peek_s"] = _thrownGt is { } t && _sightGt is { } g ? Math.Round(g - t, 2) : null;
        row["rifle_before_seen"] = prep && _thrownGt != null ? RifleFirst : null;
        if (_d.Test) row["test_dry"] = _testNade && _thrownGt == null;
    }
}
