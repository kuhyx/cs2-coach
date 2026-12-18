// Game helpers every drill uses: a player's loadout and place from the session (Side),
// moving a pawn along a recorded path (Path16), and the game's own spotting.
using System.Numerics;
using System.Text.Json.Serialization;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Memory;

namespace DrillCore;

/// <summary>One player's start: gun (weapon_ classname), health, armor, helmet; where and how he looks.</summary>
public sealed class Side
{
    [JsonPropertyName("weapon")] public string Weapon { get; set; } = "weapon_ak47";
    [JsonPropertyName("health")] public int Health { get; set; } = 100;
    [JsonPropertyName("armor")] public int Armor { get; set; }
    [JsonPropertyName("helmet")] public bool Helmet { get; set; }
    [JsonPropertyName("pos")] public float[]? Pos { get; set; }      // x, y, z
    [JsonPropertyName("ang")] public float[]? Ang { get; set; }      // pitch, yaw
}

public static class Game
{
    /// <summary>Knife plus the side's gun, its health, armor and helmet.</summary>
    public static void Equip(CCSPlayerController c, Side s)
    {
        c.RemoveWeapons();
        c.GiveNamedItem("weapon_knife");
        c.GiveNamedItem(s.Weapon);
        var pawn = c.PlayerPawn.Value;
        if (pawn == null) return;
        pawn.Health = s.Health > 0 ? s.Health : 100;
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
        pawn.ArmorValue = s.Armor;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_ArmorValue");
        if (pawn.ItemServices != null)
        {
            new CCSPlayer_ItemServices(pawn.ItemServices.Handle).HasHelmet = s.Helmet;
            Utilities.SetStateChanged(pawn, "CBasePlayerPawn", "m_pItemServices");
        }
    }

    /// <summary>The side at 1 HP and no armor: where a bot fights back, any hit he takes kills him
    /// (kuhy, 2026-12-17: "ALWAYS make me have LOWEST POSSIBLE HP, and NO ARMOR AT ALL, so that I
    /// get punished asap if I fail").</summary>
    public static Side Fragile(Side s) =>
        new() { Weapon = s.Weapon, Health = 1, Armor = 0, Helmet = false, Pos = s.Pos, Ang = s.Ang };

    /// <summary>The side at full health, full armor and a helmet: an enemy bot, whatever its match
    /// health was (kuhy, 2026-12-18: "make bots have MAX HP AND ARMOR POSSIBLE on competitive (so I
    /// believe 100 on both) ALWAYS EVEN if the original scenario did NOT have my enemy have max hp/armor").</summary>
    public static Side Sturdy(Side s) =>
        new() { Weapon = s.Weapon, Health = 100, Armor = 100, Helmet = true, Pos = s.Pos, Ang = s.Ang };

    /// <summary>Stand the player where the side says, looking the way it says, at rest.</summary>
    public static void Place(CCSPlayerController c, Side s)
    {
        if (s.Pos is not { Length: 3 } pos) return;
        var a = s.Ang is { Length: 2 } g ? g : new[] { 0f, 0f };
        Move(c, new Pose(pos[0], pos[1], pos[2], a[1], a[0], 0, 0, 0));
    }

    static readonly string[] Nades = { "smokegrenade_projectile", "molotov_projectile", "incgrenade_projectile",
                                       "flashbang_projectile", "hegrenade_projectile", "decoy_projectile", "inferno" };

    /// <summary>Every grenade, smoke and fire on the map gone, as a practice server's .clear (kuhy,
    /// 2026-12-18: "smokes should disappear automatically when I am supposed to throw next one,
    /// right now I can 'smoke myself' out and not see anything"). Returns how many.</summary>
    public static int ClearNades()
    {
        var n = 0;
        foreach (var name in Nades)
            foreach (var e in Utilities.FindAllEntitiesByDesignerName<CBaseEntity>(name))
                if (e.IsValid) { e.Remove(); n++; }
        return n;
    }

    /// <summary>Put the pawn at a pose: position, view and velocity.</summary>
    public static void Move(CCSPlayerController c, Pose q)
    {
        var pawn = c.PlayerPawn.Value;
        if (pawn == null) return;
        pawn.Teleport(new Vector3(q.X, q.Y, q.Z), new Vector3(q.Pitch, q.Yaw, 0), new Vector3(q.Vx, q.Vy, q.Vz));
        pawn.EyeAngles.X = q.Pitch;
        pawn.EyeAngles.Y = q.Yaw;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_angEyeAngles");
    }

    /// <summary>The game's own spotting (radar): `target` is seen by `watcher`.</summary>
    public static bool Spotted(CCSPlayerController target, CCSPlayerController watcher)
    {
        var pawn = target.PlayerPawn.Value;
        if (pawn == null) return false;
        var mask = pawn.EntitySpottedState.SpottedByMask;
        var slot = watcher.Slot;
        return slot is >= 0 and < 64 && (mask[slot / 32] & (1u << (slot % 32))) != 0;
    }

    /// <summary>Hold the pawn where it is (no walking, no gravity) or let it move again.</summary>
    public static void Freeze(CCSPlayerController c, bool on)
    {
        var pawn = c.PlayerPawn.Value;
        if (pawn == null) return;
        var t = on ? MoveType_t.MOVETYPE_NONE : MoveType_t.MOVETYPE_WALK;
        pawn.MoveType = t;
        Schema.SetSchemaValue(pawn.Handle, "CBaseEntity", "m_nActualMoveType", (int)t);
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_MoveType");
    }

    /// <summary>Set the pawn's ground velocity (keep its vertical part): the game's own movement
    /// carries it on, so it goes nowhere while frozen (unlike a teleport).</summary>
    public static void Push(CCSPlayerController c, float vx, float vy)
    {
        var pawn = c.PlayerPawn.Value;
        if (pawn?.AbsVelocity is not { } v) return;
        pawn.Teleport(null, null, new Vector3(vx, vy, v.Z));
    }

    /// <summary>A-D only: drop the part of the pawn's ground velocity along its view (W/S),
    /// keep the sideways and vertical parts. True when there was some to drop.</summary>
    public static bool SideOnly(CCSPlayerController c, float slack = 5f)
    {
        var pawn = c.PlayerPawn.Value;
        if (pawn?.AbsVelocity is not { } v) return false;
        var yaw = pawn.EyeAngles.Y * MathF.PI / 180f;
        float fx = MathF.Cos(yaw), fy = MathF.Sin(yaw);
        var along = v.X * fx + v.Y * fy;
        if (MathF.Abs(along) < slack) return false;
        pawn.Teleport(null, null, new Vector3(v.X - along * fx, v.Y - along * fy, v.Z));
        return true;
    }

    /// <summary>Horizontal speed of the player's pawn, units/s.</summary>
    public static float Speed(CCSPlayerController c)
    {
        var v = c.PlayerPawn.Value?.AbsVelocity;
        return v == null ? 0f : MathF.Sqrt(v.X * v.X + v.Y * v.Y);
    }
}

/// <summary>Position, view and velocity at a time on a recorded path.</summary>
public readonly record struct Pose(float X, float Y, float Z, float Yaw, float Pitch, float Vx, float Vy, float Vz);

/// <summary>A recorded path ([t, x, y, z, yaw, pitch] rows, 16 a second), interpolated to the tick.</summary>
public static class Path16
{
    public static Pose At(List<float[]> f, float t)
    {
        if (f.Count == 0) return default;
        if (t <= f[0][0]) return Make(f[0], f[0], 0f);
        for (var i = 0; i < f.Count - 1; i++)
        {
            if (t <= f[i + 1][0])
            {
                var span = f[i + 1][0] - f[i][0];
                return Make(f[i], f[i + 1], span > 0 ? (t - f[i][0]) / span : 1f);
            }
        }
        var n = f.Count;
        return Make(n > 1 ? f[n - 2] : f[n - 1], f[n - 1], 1f);
    }

    static Pose Make(float[] a, float[] b, float u)
    {
        var dt = b[0] - a[0];
        float L(int k) => a[k] + (b[k] - a[k]) * u;
        float V(int k) => dt > 0 ? (b[k] - a[k]) / dt : 0f;
        return new Pose(L(1), L(2), L(3), Angle(a[4], b[4], u), L(5), V(1), V(2), V(3));
    }

    /// <summary>Yaw the short way round (179 to -179 is 2 degrees, not 358).</summary>
    public static float Angle(float a, float b, float u)
    {
        var d = ((b - a) % 360f + 540f) % 360f - 180f;
        return a + d * u;
    }
}
