// PeekReplay.Duel.cs: how each duel went, on its row (review 1797596495: spot 1's head-first losses, a P250 head
// hit on a helmeted SG553 that didn't kill, and spot 8's, where the killer shot first, read the same in the rows:
// head_first true, lost). The row logs the damage he dealt ("dmg_dealt"), the bot's HP at the rep's end
// ("bot_hp_end"), and in seconds into the rep when the bot first spotted him (Game.Spotted(me, bot), "saw_t"),
// his first shot ("first_shot_t") and the bot's ("bot_first_shot_t", its first weapon_fire). The flash tells
// which one it was: "HEAD HIT, 24 HP left: second bullet faster", "HE SHOT FIRST by 0.18 s".
// The strafe drill's rows log dmg_dealt and bot_hp_end the same way (StrafeDrill.Judge.cs).
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    int _dmgDealt;              // damage he dealt the bot this rep
    float? _botSawGt, _botShotGt;  // the bot first spotted him; the bot's first shot (game time)
    int? _botHpEnd;             // the bot's HP when the rep ended

    void ResetDuel()
    {
        _dmgDealt = 0;
        _botSawGt = _botShotGt = null;
        _botHpEnd = null;
        PlaceOther();  // PeekReplay.Other.cs
        PlaceLine();  // PeekReplay.Line.cs
    }

    /// <summary>Every tick of a rep: the first one the bot spots him on.</summary>
    void BotSaw(CCSPlayerController me, CCSPlayerController bot, float now)
    {
        if (_botSawGt == null && KillerSawMe(me, bot)) _botSawGt = now;  // Marks.cs
        OtherTick(now);
    }

    /// <summary>The bot fired (not a knife): its first shot of the rep.</summary>
    void BotFired(string weapon, float now)
    {
        if (weapon.Contains("knife")) return;
        _botShotGt ??= now;
        KillerShot();  // PeekReplay.Other.cs
    }

    double? RepT(float? gt) => gt is { } t ? Math.Round(t - _repStart, 2) : null;

    /// <summary>The row's duel fields; reads the bot's HP, so the flash can tell it.</summary>
    Dictionary<string, object?> DuelRow(CCSPlayerController? bot)
    {
        _botHpEnd = bot?.PlayerPawn.Value?.Health is { } hp ? Math.Max(hp, 0) : null;
        var row = new Dictionary<string, object?>
        {
            ["dmg_dealt"] = _dmgDealt, ["bot_hp_end"] = _botHpEnd, ["saw_t"] = RepT(_botSawGt),
            ["first_shot_t"] = RepT(_shotGt), ["bot_first_shot_t"] = RepT(_botShotGt),
        };
        OtherRow(row);
        LineRow(row);
        return row;
    }

    /// <summary>The flash's duel lines (after DuelRow): a head hit that left him alive (not on a no_followup:
    /// its headline says it, PeekReplay.Follow.cs), a bot that shot first.</summary>
    string DuelText(string result) => DuelText(result is NoFollowup or HeldLoss ? null : _firstHead, _botHpEnd, RepT(_shotGt), RepT(_botShotGt));

    static string DuelText(bool? head, int? botHp, double? mine, double? his) =>
        (head == true && botHp > 0 ? $"\nHEAD HIT, {botHp} HP left: second bullet faster" : "")
        + (his is { } b && mine is { } m && b < m ? $"\nHE SHOT FIRST by {m - b:0.00} s" : "");
}
