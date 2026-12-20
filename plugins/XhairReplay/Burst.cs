// A held spray at long range fails the rep (idea 1797606364-4; review 1797606364: spot 30's rep 93
// was a 10-shot loss with 0 headshots, spot 7 had an 8-shot USP rep, and a "lost" with 10 shots was
// the same label as a "lost" with 1; his round 3 lesson: short bursts at about 1000u). A burst is a
// run of shots with less than GapS between them; the longest is logged as "burst_max". Farther than
// RifleU (PistolU for a pistol) a burst of more than Shots ends the rep at its 4th shot as
// "sprayed", a loss for the spot's weight and streak, the note line telling the fix (the result
// line stays one picture and the word on the board: no new line or flash). Idea 1797771641-4 lowered
// RifleU from 1200 to 800 u (review 1797771641: spot 25, Long A vs Long Doors at 910 u, went 0 for 8
// with bursts of 5, 4, 13, 6, 6, 7 and 4 shots and the rule never stepped in).
namespace XhairReplay;

public static class Burst
{
    /// <summary>Shots closer together than this are one burst.</summary>
    public const float GapS = 0.25f;

    /// <summary>A burst of more shots than this, at range, is a spray.</summary>
    public const int Shots = 3;

    /// <summary>Ground distance (units) past which a held burst fails: rifles and the rest, pistols.</summary>
    public const float RifleU = 800f, PistolU = 700f;

    /// <summary>The rep's note (the line the pause already shows) when it ends sprayed.</summary>
    public const string Note = "tap 1–3 at this range, then reset";

    static readonly HashSet<string> Pistols = new()
    {
        "weapon_glock", "weapon_hkp2000", "weapon_usp_silencer", "weapon_p250", "weapon_fiveseven",
        "weapon_tec9", "weapon_cz75a", "weapon_deagle", "weapon_elite", "weapon_revolver",
    };

    /// <summary>The distance past which a burst with this gun fails.</summary>
    public static float Limit(string weapon) => Pistols.Contains(weapon) ? PistolU : RifleU;

    /// <summary>A burst of `run` shots at `ground` units with this gun fails the rep.</summary>
    public static bool Sprayed(string weapon, float ground, int run) => run > Shots && ground > Limit(weapon);
}

/// <summary>One rep's shots as bursts.</summary>
public sealed class BurstRun
{
    float? _last;

    /// <summary>The shots in the burst now.</summary>
    public int Run { get; private set; }

    /// <summary>The longest burst so far.</summary>
    public int Max { get; private set; }

    /// <summary>The gun's distance (units) when the longest burst last grew; null: no shot yet.</summary>
    public float? MaxU { get; private set; }

    /// <summary>A shot at `now` (s) from `ground` units away: the burst's length after it.</summary>
    public int Shot(float now, float ground)
    {
        Run = _last is { } l && now - l < Burst.GapS ? Run + 1 : 1;
        _last = now;
        if (Run > Max) { Max = Run; MaxU = ground; }
        return Run;
    }
}
