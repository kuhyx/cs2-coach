// PeekReplay: a pistol at range is one tap, then the reset, idea 1797597201-2 (review 1797597201: in 3
// straight losses on spot 11 he fired 8 USP shots at a bot standing still in the Mid Doors gap and hit
// nothing; spray_miss, PeekReplay.Spray.cs, needs 5 bullets past 900 u, so it never ended those reps).
// Every shot's time in the rep is kept (OnFire). With a pistol, past PistolFarU from the bot, a shot under
// ResetS after his last one, before any hit, ends the rep as "pistol_spam": a loss (Progress.Record), the
// flash "USP at range: one tap, wait for the reset". Every row logs "tap_gap_ms", the median time between
// his shots (null under 2 shots).
// Self-test: once the spray_miss spot was lost twice in a row, the next rep (until one ends so) is the pistol rep:
// any gun at any range is taken as a pistol at range, and its hits are not told (as the spray rep's), so
// the bot playing me's second bullet, ~0.1 s after its first, ends it; its row says "test_pistol".
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float PistolFarU = 600f;  // farther than this a pistol is one tap at a time
    const float ResetS = 0.30f;     // a shot sooner than this after his last one is spam
    const string PistolSpam = "pistol_spam";

    static readonly string[] Pistols = { "glock", "usp_silencer", "hkp2000", "p250", "fiveseven", "tec9", "cz75a", "deagle", "elite", "revolver" };
    static readonly Dictionary<string, string> GunNames = new()
    {
        ["usp_silencer"] = "USP", ["hkp2000"] = "P2000", ["glock"] = "Glock", ["fiveseven"] = "Five-SeveN", ["tec9"] = "Tec-9",
        ["cz75a"] = "CZ75", ["deagle"] = "Deagle", ["elite"] = "Dualies", ["revolver"] = "R8",
    };

    readonly List<float> _shotAt = new();  // his shots' times this rep
    string _gun = "";                      // the gun of his last shot (weapon_ cut off)
    bool _testPistol;                      // self-test: this rep is the pistol rep
    bool _testSpammed;                     // self-test: a rep ended pistol_spam

    /// <summary>A new rep (ResetSpray): no shots yet. True if it is the self-test's pistol rep.</summary>
    bool ResetPistol()
    {
        _shotAt.Clear();
        _testPistol = _d.Test && !TestAfk && !_testPush && _testTwice && !_testSpammed;
        return _testPistol;
    }

    public static bool IsPistol(string gun) => Pistols.Contains(gun);

    /// <summary>A pistol shot at range too soon after the last: spam (before any hit).</summary>
    public static bool Spam(string gun, float? dist, float? gapS, int hits) =>
        IsPistol(gun) && dist > PistolFarU && gapS < ResetS && hits == 0;

    /// <summary>His shot (OnFire): how the rep ends on it, spray_miss or pistol_spam, or null (it goes on).</summary>
    string? ShotEnds(CCSPlayerController me, string weapon, float now)
    {
        var sprayed = Sprayed(me, weapon);  // first: it sets _dist
        float? gap = _shotAt.Count > 0 ? now - _shotAt[^1] : null;
        _shotAt.Add(now);
        _gun = weapon.Replace("weapon_", "");
        HeldShot(me, now);  // PeekReplay.Held.cs
        var spam = _d.On("pistol_spam") && (_testPistol ? gap < ResetS && _myHits == 0 : !AtOtherMan && Spam(_gun, _dist, gap, _myHits));
        PickTarget(me);  // PeekReplay.Other.cs
        if (sprayed) return SprayMiss;
        if (!spam) return null;
        _d.Trace($"pistol spam: {gap:0.00} s after his last shot at {_dist:0} u, no hit: the rep ends");
        _testSpammed |= _d.Test;
        return PistolSpam;
    }

    /// <summary>The median time between his shots this rep, in ms (null under 2 shots).</summary>
    public static int? MedianGapMs(IReadOnlyList<float> at)
    {
        if (at.Count < 2) return null;
        var gaps = Enumerable.Range(1, at.Count - 1).Select(i => at[i] - at[i - 1]).OrderBy(g => g).ToList();
        var n = gaps.Count;
        var m = n % 2 == 1 ? gaps[n / 2] : (gaps[n / 2 - 1] + gaps[n / 2]) / 2;
        return (int)MathF.Round(m * 1000);
    }

    /// <summary>The row's pistol fields (in SprayRow).</summary>
    void PistolRow(Dictionary<string, object?> row)
    {
        row["tap_gap_ms"] = MedianGapMs(_shotAt);
        if (_d.Test) row["test_pistol"] = _testPistol;
        FollowRow(row);  // PeekReplay.Follow.cs
    }

    /// <summary>The gun's name on the HUD.</summary>
    string GunName => GunNames.GetValueOrDefault(_gun, _gun.ToUpperInvariant());

    /// <summary>The flash's headline for a pistol_spam (Told).</summary>
    string SpamText() => $"{GunName} at range: one tap, wait for the reset";

    /// <summary>The flash's line under the headline for a spray_miss or a pistol_spam.</summary>
    string EndText(string result) => result switch
    {
        SprayMiss => SprayText(),
        PistolSpam => $"\n{(_shotAt[^1] - _shotAt[^2]) * 1000:0} ms between taps, no hit at {_dist:0} u",
        _ => "",
    };
}
