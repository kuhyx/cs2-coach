// PeekReplay: every enemy has 100 HP, 100 armor and a helmet, on every spot, always (Game.Sturdy; kuhy, 2026-12-19: "max hp
// and armor and helmet and everything always for enemy"). The ladder that took the helmet off and slowed him after 6
// reps without a win (idea 1797684198-0) broke that and is gone (kuhy, 2027-01-02: "ALL OPPONENTS should have 100% hp
// and 100% armor and helmet"). Each rep row logs "killer_armor" and "killer_helmet", read off his pawn a tick after
// Equip; the self-test fails on a rep without them (coach.peekstage).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    int? _killerArmor;    // this rep's, read a tick after Equip
    bool? _killerHelmet;

    /// <summary>The session's progress (OnSession, before a hot reload's Load).</summary>
    Progress? NewProgress()
    {
        if (_d.Session is not { } s) return null;
        var p = new Progress(s.Spots.Count, s.WinsNeeded, s.LapWins, s.StartSpot - 1);
        if (_d.Test) (p.Cap, p.Slump) = (Progress.TestCap, Progress.NoSlump);  // Park.cs, Slump.cs
        p.BackInit(s.Spots);  // Back.cs
        return p;
    }

    /// <summary>Place: the killer at full HP, armor and helmet; read back a tick later for the row.</summary>
    void EquipKiller(CCSPlayerController bot, Spot s)
    {
        Game.Equip(bot, Game.Sturdy(s.Killer));
        (_killerArmor, _killerHelmet) = (null, null);
        var rep = _repStart;
        Server.NextFrame(() =>
        {
            if (rep != _repStart || !bot.IsValid || bot.PlayerPawn.Value is not { ItemServices: { } items } pawn) return;
            (_killerArmor, _killerHelmet) = (pawn.ArmorValue, new CCSPlayer_ItemServices(items.Handle).HasHelmet);
        });
    }

    /// <summary>The rep row's (after Record, before Next).</summary>
    Dictionary<string, object?> EnemyRow() => new()
    {
        ["killer_armor"] = _killerArmor, ["killer_helmet"] = _killerHelmet, ["back_from_rest"] = _progress?.BackWhy(_progress.Current),
    };
}
