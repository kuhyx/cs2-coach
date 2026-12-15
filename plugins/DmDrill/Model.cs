// The rule deathmatch without the game: session file, the rule, bursts, gun rotation, HUD text.
using System.Text.Json.Serialization;
using DrillCore;

namespace DmDrill;

public sealed class Session : DrillSession
{
    /// <summary>His guns (weapon_ classnames), most used first: they rotate.</summary>
    [JsonPropertyName("guns")] public List<string> Guns { get; set; } = new() { "weapon_ak47" };
    /// <summary>"tap": stop, then at most BurstMax bullets; "hs": only headshot kills count, no spray past BurstMax.</summary>
    [JsonPropertyName("rule")] public string Rule { get; set; } = "tap";
    [JsonPropertyName("burst_max")] public int BurstMax { get; set; } = 5;
    /// <summary>Per gun: the speed (units/s) above which a shot is a moving shot.</summary>
    [JsonPropertyName("limits")] public Dictionary<string, float> Limits { get; set; } = new();
    /// <summary>Seconds of play that make the session complete.</summary>
    [JsonPropertyName("secs")] public int Secs { get; set; } = 600;

    public float Limit(string weapon, string gun) =>
        Limits.TryGetValue(weapon, out var l) || Limits.TryGetValue(gun, out l) ? l : 78f;

    public string RuleText => Rule == "hs"
        ? $"headshot kills only, at most {BurstMax} bullets"
        : $"stop, then at most {BurstMax} bullets";
}

/// <summary>His shots in bursts: a burst ends after a gap of GapS with no shot.</summary>
public sealed class Burst
{
    public const float GapS = 0.22f;   // a rifle fires every 0.1 s: longer is a new tap
    float _last = -1000f;
    public int Count { get; private set; }
    /// <summary>His speed at the burst's first shot (units/s).</summary>
    public float? Speed { get; private set; }

    public void Shot(float now, float speed)
    {
        if (now - _last > GapS)
        {
            Count = 0;
            Speed = speed;
        }
        Count++;
        _last = now;
    }

    public void Reset()
    {
        Count = 0;
        Speed = null;
        _last = -1000f;
    }
}

/// <summary>Kills by the rule, deaths; which gun he has.</summary>
public sealed class Tally
{
    readonly int _guns;
    public int Gun { get; private set; }
    public int Kills { get; private set; }
    public int Ok { get; private set; }
    public int Deaths { get; set; }

    public Tally(int guns) => _guns = Math.Max(1, guns);

    /// <summary>The rule (coach.dmdrill): the burst within the max, and then tap = not moving at
    /// its first shot, hs = a headshot.</summary>
    public static bool Judge(string rule, int burst, int burstMax, bool moving, bool headshot) =>
        burst <= burstMax && (rule == "hs" ? headshot : !moving);

    public void Kill(bool ok)
    {
        Kills++;
        if (ok) Ok++;
    }

    public void NextGun() => Gun = (Gun + 1) % _guns;

    public string Footer(double secondsLeft) =>
        $"kills by the rule {Ok}/{Kills} · deaths {Deaths} · {DrillKit.Clock(secondsLeft)} left";
}
