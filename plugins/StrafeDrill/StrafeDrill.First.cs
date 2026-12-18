// StrafeDrill's first bullet at long range (review 1797518682-4): at 884 units or more, 9 of 19
// wins started with a 26 to 42 damage body hit (mid range: 15 of 15 on the head). The row names
// where his first hit landed ("first_hit") and whether the spot is long; at a spot LongDist or
// more the flash after the rep says it ("first bullet: CHEST"). A win is clean (the only thing
// that lowers a spot's weight) only with a first hit on the head (_head, the first hit's group),
// so a body-first win keeps the spot's weight as it was.
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float LongDist = 850f;  // a spot this far or more: the first bullet's place is told
    int? _firstGroup;  // the hitgroup of his first hit on the bot

    /// <summary>The first hit's place: head, neck, chest, stomach, arm, leg, else body.</summary>
    static string Place(int hitgroup) => hitgroup switch
    {
        HitgroupHead => "head", 2 => "chest", 3 => "stomach", 4 or 5 => "arm", 6 or 7 => "leg", 8 => "neck", _ => "body",
    };

    /// <summary>The killer's gun, at 100 HP, 100 armor and a helmet (Game.Sturdy). Self-test, at a long spot: his knife only, so
    /// the bot playing me (1 HP) lands the first hit there; with his gun he won every long rep
    /// (bot e2e: BDoors vs Mid Doors at 871, lost twice, no hit). At a close pistol spot: no
    /// weapon at all (StrafeDrill.Streak.cs), the knife won there before a shot.</summary>
    void Arm(CCSPlayerController bot, Spot s)
    {
        Game.Equip(bot, _d.Test ? s.Killer : Game.Sturdy(s.Killer));  // 100 HP, 100 armor (self-test: as in the match)
        if (!_d.Test || (s.Dist < LongDist && !s.ClosePistol)) return;
        bot.RemoveWeapons();
        if (!s.ClosePistol) bot.GiveNamedItem("weapon_knife");
    }

    string? FirstHit => _firstGroup is { } g ? Place(g) : null;

    /// <summary>The flash's line at a long spot: "first bullet: CHEST" (a body-first win: no clean win).</summary>
    string FirstText(Spot s, bool won) => s.Dist < LongDist || FirstHit is not { } f ? ""
        : $"\nfirst bullet: {f.ToUpperInvariant()}" + (won && f != "head" ? " (no clean win: aim a head higher)" : "");
}
