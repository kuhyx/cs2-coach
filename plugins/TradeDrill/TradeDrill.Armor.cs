// The killer's armor and helmet on each rep row ("killer_armor", "killer_helmet"), read off his pawn on
// the first live tick after the cue, before any hit (review 1797609176: five losses were one 63-94 damage
// pistol hit that left the killer alive, most likely a head hit his helmet took, and no row could tell that
// from a body hit). He fights at 100 armor with a helmet, not his match's armor (kuhy, 2026-12-18, 7115864:
// "make bots have MAX HP AND ARMOR POSSIBLE ... ALWAYS EVEN if the original scenario did NOT have my enemy
// have max hp/armor"); the self-test's killer has none (coach.tradedrill.in_view).
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    int? _killerArmor;
    bool? _killerHelmet;

    void ResetArmor() => (_killerArmor, _killerHelmet) = (null, null);

    /// <summary>Live, once a rep: the killer's armor and helmet as he fights.</summary>
    void NoteArmor(CCSPlayerController k)
    {
        if (_killerArmor != null || k.PlayerPawn.Value is not { } pawn) return;
        _killerArmor = pawn.ArmorValue;
        _killerHelmet = pawn.ItemServices != null && new CCSPlayer_ItemServices(pawn.ItemServices.Handle).HasHelmet;
    }

    /// <summary>The row's armor fields: as read, else (a rep that ended on its cue tick) as the spot gave them.</summary>
    Dictionary<string, object?> ArmorFields() => new()
    {
        ["killer_armor"] = _killerArmor ?? Current?.Killer.Armor, ["killer_helmet"] = _killerHelmet ?? Current?.Killer.Helmet,
    };
}
