// PeekReplay: the HP and armor he starts a rep with. His rep is 1 HP, no armor (Game.Fragile; kuhy,
// 2026-12-17: "ALWAYS make me have LOWEST POSSIBLE HP, and NO ARMOR AT ALL"): any hit kills him, so a
// body-first win can't survive a trade. Review 1797519465 saw 100 HP, 13 HP with 59 armor and 80 HP with
// 87 armor on his HUD: that session (15:57-16:02) still ran the plugin that gave him his match health
// and armor; Game.Fragile came at 16:06 (3a2e09c). So it is checked now: a tick after Equip the plugin
// reads his pawn; if anything (his respawn, the game) left it off what was asked, it sets it again (at
// most twice more, a tick apart). The row logs what the rep started with ("hp", "armor").
// Self-test: the bot playing him is sturdy (300 HP, 100 armor helmet: at 1 HP the killer, aimed at him and
// already firing, won nearly every test duel before he shot), except in the away rep, where nobody
// fights: that one gets Game.Fragile as the real drill, and the e2e checks it started at 1 HP, 0 armor.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const int TestHp = 300, TestArmor = 100;  // self-test: the bot playing me (coach.peekreplay.STURDY)
    int? _hp, _armor;                          // this rep's start, read a tick after Equip

    /// <summary>What he starts a rep with: Fragile, or in the self-test (not its away rep) the sturdy body.</summary>
    Side Body(Side me) => _d.Test && !TestAfk
        ? new Side { Weapon = me.Weapon, Health = TestHp, Armor = TestArmor, Helmet = true, Pos = me.Pos, Ang = me.Ang }
        : Game.Fragile(me);

    /// <summary>A tick after Equip: read his HP and armor for the row; off what was asked, set them again.</summary>
    void Vitals(CCSPlayerController me, Side want, int left = 2)
    {
        _hp = _armor = null;
        var rep = _repStart;
        Server.NextFrame(() =>
        {
            if (rep != _repStart || !me.IsValid || me.PlayerPawn.Value is not { } pawn) return;  // a new rep
            (_hp, _armor) = (pawn.Health, pawn.ArmorValue);
            if (_hp == want.Health && _armor == want.Armor || left == 0) return;
            _d.Trace($"rep start: {_hp} HP, {_armor} armor, not {want.Health}/{want.Armor}: set again");
            pawn.Health = want.Health;
            Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
            pawn.ArmorValue = want.Armor;
            Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_ArmorValue");
            Vitals(me, want, left - 1);
        });
    }
}
