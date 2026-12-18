// The T bots that play the enemies: placed where they stood, looking where they looked, held there.
// Known: a stopped bot's eyes do not keep the placed yaw. In the util e2e of 2026-12-18 every bot
// looked at about 106-114 degrees wherever it was placed (the flash's burst trace), and setting
// m_angEyeAngles every tick did not hold either, so a flash blinds the bots as they look then.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace UtilityDrill;

public sealed partial class UtilityDrill
{
    /// <summary>A bot where the enemy stood, looking where he looked, held there; `fresh`: full health and armor too.</summary>
    static void PlaceBot(CCSPlayerController b, float[] at, bool fresh)
    {
        if (fresh) Game.Equip(b, new Side { Weapon = "weapon_glock", Health = 100, Armor = 100, Helmet = true });
        Game.Move(b, new Pose(at[0], at[1], at[2], Yaw(at), 0, 0, 0, 0));
        Game.Freeze(b, true);
    }

    static float Yaw(float[] at) => at.Length > 3 ? at[3] : 0f;

    /// <summary>Every bot of the spot alive within DriftU of where he stands.</summary>
    bool BotsInPlace(Spot s)
    {
        var bots = Bots();
        if (bots.Count < s.Bots.Count) return false;
        for (var i = 0; i < s.Bots.Count; i++)
        {
            if (bots[i].PlayerPawn.Value is not { } pawn || !bots[i].PawnIsAlive || pawn.AbsOrigin is not { } o) return false;
            float dx = o.X - s.Bots[i][0], dy = o.Y - s.Bots[i][1];
            if (dx * dx + dy * dy > DriftU * DriftU) return false;
        }
        return true;
    }

    /// <summary>Freeze does not always hold a bot (StrafeDrill.Bot.cs): one pushed off goes back.</summary>
    void HoldBots(Spot s)
    {
        var bots = Bots();
        for (var i = 0; i < Math.Min(bots.Count, s.Bots.Count); i++)
        {
            if (!bots[i].PawnIsAlive || bots[i].PlayerPawn.Value?.AbsOrigin is not { } o) continue;
            float dx = o.X - s.Bots[i][0], dy = o.Y - s.Bots[i][1];
            if (dx * dx + dy * dy > DriftU * DriftU) PlaceBot(bots[i], s.Bots[i], fresh: false);
        }
    }
}
