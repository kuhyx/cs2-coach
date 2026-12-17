// The utility drill without the game: session file, spot rotation, the throw formula, the score of a throw.
using System.Text.Json.Serialization;
using DrillCore;

namespace UtilityDrill;

/// <summary>One flash, HE or molotov of his matches (written by coach.utildrill), with the enemies near its burst.</summary>
public sealed class Spot
{
    [JsonPropertyName("nade")] public string Nade { get; set; } = "flashbang";   // flashbang|hegrenade|molotov
    [JsonPropertyName("weapon")] public string Weapon { get; set; } = "weapon_flashbang";
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    /// <summary>Where he stood (player origin), [pitch, yaw] of his throw.</summary>
    [JsonPropertyName("pos")] public float[] Pos { get; set; } = new float[3];
    [JsonPropertyName("ang")] public float[] Ang { get; set; } = new float[2];
    [JsonPropertyName("land")] public float[] Land { get; set; } = new float[3];
    [JsonPropertyName("vel")] public float[]? Vel { get; set; }
    /// <summary>The enemies alive near the burst in the match: [x, y, z, yaw] each.</summary>
    [JsonPropertyName("bots")] public List<float[]> Bots { get; set; } = new();
    /// <summary>What his match throw did (blind seconds or damage on enemies), and on his team.</summary>
    [JsonPropertyName("match")] public float Match { get; set; }
    [JsonPropertyName("match_team")] public float MatchTeam { get; set; }
    /// <summary>A useful throw: at least this (blind seconds, damage), his own taken off.</summary>
    [JsonPropertyName("need")] public float Need { get; set; } = 2f;
    [JsonPropertyName("unit")] public string Unit { get; set; } = "s blind";

    public bool Flash => Nade == "flashbang";
    public bool Fire => Nade is "molotov" or "incgrenade";

    /// <summary>Facing the burst, level: where he stands at the start (the throw is his).</summary>
    public Side Start => new()
    {
        Weapon = Weapon, Pos = Pos,
        Ang = new[] { 0f, MathF.Atan2(Land[1] - Pos[1], Land[0] - Pos[0]) * 180f / MathF.PI },
    };

    /// <summary>The goal in words, for the HUD.</summary>
    public string Goal => (Flash ? "blind them" : Fire ? "burn them" : "hurt them") + $": {Need:0.#} {Unit} needed";
}

public sealed class Session : DrillSession
{
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
    [JsonPropertyName("laps")] public int Laps { get; set; } = 1;
    /// <summary>Throws at a spot; the first is the one that counts.</summary>
    [JsonPropertyName("tries")] public int Tries { get; set; } = 2;

    /// <summary>Bots the session needs at once: the most a spot has (the server has 3 free slots).</summary>
    public int BotsNeeded => Math.Min(3, Spots.Count == 0 ? 0 : Spots.Max(s => s.Bots.Count));
}

/// <summary>What one throw did: on the bots (hit) and on him (self).</summary>
public sealed class Effect
{
    public float Hit { get; private set; }
    public float Self { get; private set; }

    public void Add(bool onMe, float v)
    {
        if (onMe) Self += v;
        else Hit += v;
    }

    public float Value => Hit - Self;
    public bool Useful(Spot s) => Value >= s.Need;

    public string Line(Spot s) =>
        $"{(Useful(s) ? "USEFUL" : "WASTED")} · {Hit:0.#} {s.Unit}" + (Self > 0 ? $" (on you: {Self:0.#})" : "")
        + $" · match: {s.Match:0.#}" + (s.MatchTeam > 0 ? $" (on your team: {s.MatchTeam:0.#})" : "");
}

public static class Throw
{
    public const float Speed = 675f;   // CS:GO: 750 * 0.9 at full strength (left click)
    public const float EyeZ = 64f;     // standing eye over the origin
    public const float Gravity = 0.4f; // a thrown nade falls at 0.4 x sv_gravity

    public static string Projectile(string nade) => nade is "molotov" or "incgrenade" ? "molotov_projectile" : nade + "_projectile";

    /// <summary>CS:GO's ThrowGrenade (as NadeDrill's Model.cs): the pitch raised by up to 10
    /// degrees, 675 u/s along it plus 1.25 x his own velocity, from 16 units before the eye.</summary>
    public static (float[] src, float[] vel) From(float[] pos, float pitch, float yaw, float[]? own)
    {
        if (pitch > 90f) pitch -= 360f;
        else if (pitch < -90f) pitch += 360f;
        pitch -= (90f - MathF.Abs(pitch)) * 10f / 90f;
        var p = pitch * MathF.PI / 180f;
        var y = yaw * MathF.PI / 180f;
        var f = new[] { MathF.Cos(p) * MathF.Cos(y), MathF.Cos(p) * MathF.Sin(y), -MathF.Sin(p) };
        var v = own is { Length: 3 } o ? o : new float[3];
        var src = new float[3];
        var vel = new float[3];
        for (var i = 0; i < 3; i++)
        {
            src[i] = pos[i] + (i == 2 ? EyeZ : 0f) + f[i] * 16f;
            vel[i] = f[i] * Speed + v[i] * 1.25f;
        }
        return (src, vel);
    }
}

/// <summary>Throws, first throws useful; which spot and try come next.</summary>
public sealed class Tally
{
    readonly int _spots, _tries;
    int _first, _firstUseful;
    public int Current { get; private set; }
    public int Try { get; private set; }
    public int Throws { get; private set; }
    /// <summary>Spots finished (all tries thrown or skipped), over all laps.</summary>
    public int Visits { get; private set; }

    public Tally(int spots, int tries)
    {
        _spots = Math.Max(1, spots);
        _tries = Math.Max(1, tries);
    }

    public void Record(bool counts, bool useful)
    {
        Throws++;
        if (counts)
        {
            _first++;
            if (useful) _firstUseful++;
        }
        if (++Try >= _tries) Skip();
    }

    public void Skip()
    {
        Try = 0;
        Visits++;
        Current = (Current + 1) % _spots;
    }

    public bool Done(int laps) => laps > 0 && Visits >= laps * _spots;

    /// <summary>Kept across a hot reload (DrillCore Keep.cs).</summary>
    public sealed record Saved(int First, int FirstUseful, int Current, int Try, int Throws, int Visits);
    public Saved Save() => new(_first, _firstUseful, Current, Try, Throws, Visits);
    public void Load(Saved k) => (_first, _firstUseful, Current, Try, Throws, Visits) =
        (k.First, k.FirstUseful, Math.Clamp(k.Current, 0, _spots - 1), Math.Clamp(k.Try, 0, _tries - 1), k.Throws, k.Visits);

    public string Line(Spot s) => $"Spot {Current + 1}/{_spots}: {s.Label}  (throw {Try + 1}/{_tries}{(Try == 0 ? ", counts" : "")})";

    public string Footer(double secondsLeft) =>
        $"first throws useful {_firstUseful}/{_first} · {DrillKit.Clock(secondsLeft)} left";
}
