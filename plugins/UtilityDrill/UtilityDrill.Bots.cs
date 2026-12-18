// The T bots that play the enemies: placed where they stood, looking where they looked (turned when
// they react, React.cs), held there.
// A bot's eyes come from its own look (CCSBot m_lookYaw, m_lookPitch), which the bot writes to
// them every tick, bot_stop or not: a teleport's angles or m_angEyeAngles alone were gone the
// next tick (the util e2e of 2026-12-18: every T bot looked at 106-114 degrees, the spawn's yaw,
// wherever it was placed). Face sets its look too, each tick; the row's eyes_off says how far
// the bots looked off at the burst.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace UtilityDrill;

public sealed partial class UtilityDrill
{
    /// <summary>A bot where the enemy stood, looking at `yaw` (where he looked, or turned: React.cs), held there; `fresh`: full health and armor too.</summary>
    static void PlaceBot(CCSPlayerController b, float[] at, bool fresh, float yaw)
    {
        if (fresh) Game.Equip(b, new Side { Weapon = "weapon_glock", Health = 100, Armor = 100, Helmet = true });
        Game.Move(b, new Pose(at[0], at[1], at[2], yaw, 0, 0, 0, 0));
        Game.Freeze(b, true);
        Face(b, yaw);
    }

    /// <summary>The bot looks at `yaw`, level: its own look (that its Upkeep writes to its eyes) and its eyes.</summary>
    static void Face(CCSPlayerController b, float yaw)
    {
        if (b.PlayerPawn.Value is not { } pawn) return;
        if (pawn.Bot is { } bot)
        {
            bot.LookYaw = bot.LookAheadAngle = bot.ForwardAngle = yaw;
            bot.LookPitch = bot.LookUpAngle = 0f;
            bot.LookYawVel = bot.LookPitchVel = 0f;
        }
        if (MathF.Abs(Off(pawn.EyeAngles.Y, yaw)) + MathF.Abs(pawn.EyeAngles.X) < 0.5f) return;
        pawn.EyeAngles.X = 0f;
        pawn.EyeAngles.Y = yaw;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_angEyeAngles");
    }

    /// <summary>a - b in degrees, in -180..180.</summary>
    static float Off(float a, float b) => ((a - b) % 360f + 540f) % 360f - 180f;

    float _eyesOff;

    /// <summary>At the burst: the most a bot of the spot looks off where it should (the row's eyes_off), degrees.</summary>
    float EyesOff(Spot s)
    {
        _burstAt = Server.CurrentTime;
        var bots = Bots();
        var off = 0f;
        for (var i = 0; i < Math.Min(bots.Count, s.Bots.Count); i++)
            if (bots[i].PlayerPawn.Value is { } p)
            {
                off = Math.Max(off, MathF.Abs(Off(p.EyeAngles.Y, Want(s, i))));
                Away(i, p);
            }
        return off;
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

    /// <summary>Freeze does not always hold a bot (StrafeDrill.Bot.cs): one pushed off goes back; each looks where it should.</summary>
    void HoldBots(Spot s)
    {
        var bots = Bots();
        for (var i = 0; i < Math.Min(bots.Count, s.Bots.Count); i++)
        {
            if (!bots[i].PawnIsAlive || bots[i].PlayerPawn.Value?.AbsOrigin is not { } o) continue;
            float dx = o.X - s.Bots[i][0], dy = o.Y - s.Bots[i][1];
            if (dx * dx + dy * dy > DriftU * DriftU) PlaceBot(bots[i], s.Bots[i], fresh: false, Want(s, i));
            else Face(bots[i], Want(s, i));
        }
    }
}
