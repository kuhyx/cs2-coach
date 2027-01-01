// A pistol at range is one tap at a time, idea 1797711430-5 (review 1797711430: on spot 2 his CZ75 stood 950 u
// off the P90; the first CZ shot landed 0.3 to 2 deg off, then the held auto sprayed the follow-up away: 10 reps
// did 72 to 94 damage and the killer lived). Ported from the peeks drill's pistol rule (PeekReplay.Pistol.cs, idea
// 1797597201-2). On a spot whose killer is over TapFarU from him (2D, as the hint's) with a pistol, every shot of
// the rep is timed (OnFire, Late.cs). A rep with two shots under TapGapS apart is "held": a kill in it ends
// "traded_held", no trade (traded false: a non-trade for the ladder, tries and hints, so it never counts toward
// WinsNeeded); a loss in it keeps "lost". Either way its result line names his gap, "HELD: 100 ms between shots,
// tap every 0.25 s" (idea 1797770943-3, in place of "NOT COUNTED: tap, don't hold" and "LOST: tap, don't hold"),
// one result line, no new line or flash (the HUD budget); the first shot's stop line stays as it was. Two held CZ
// reps in a row of a spot bring two P250 reps (Scaffold.cs). Every rep row logs "tap_far" (the gate), "held" and
// "tap_gap_ms" (his shortest gap between shots, null under 2 shots); coach.tradetap.
// Self-test: the gate is off there (its killer stands 150 u off with whatever gun the spot had). Once a rep ended
// lost_hit (Follow.cs) each rep is the tap rep until one ends traded_held: the killer has TestTapHp, so the bot
// playing him needs several shots, and any gun at any range counts as a pistol at range; its row says "test_tap".
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float TapFarU = 600f;     // farther than this a pistol is one tap at a time
    const float TapGapS = 0.2f;     // two shots sooner than this apart: held
    const int TestTapHp = 90;       // self-test: the tap rep's killer lives for several shots
    const string TradedHeld = "traded_held";

    static readonly string[] Pistols = { "glock", "usp_silencer", "hkp2000", "p250", "fiveseven", "tec9", "cz75a", "deagle", "elite", "revolver" };

    readonly List<float> _tapAt = new();  // his shots' times this rep
    bool _tapFar, _testTap, _testHeld;    // the gate; self-test: this rep is the tap rep; a rep ended traded_held

    /// <summary>A pistol, the killer over TapFarU away from him (2D): the spot's tap gate.</summary>
    public static bool TapSpot(string weapon, float[]? me, float[]? killer) =>
        Pistols.Contains(weapon.Replace("weapon_", "")) && me is { Length: >= 2 } a && killer is { Length: >= 2 } b
        && MathF.Sqrt((b[0] - a[0]) * (b[0] - a[0]) + (b[1] - a[1]) * (b[1] - a[1])) > TapFarU;

    /// <summary>His shortest gap between shots, in ms (null under 2 shots).</summary>
    public static int? TapGapMs(IReadOnlyList<float> at) =>
        at.Count < 2 ? null : (int)MathF.Round(Enumerable.Range(1, at.Count - 1).Min(i => at[i] - at[i - 1]) * 1000);

    /// <summary>A new rep (ResetLate, after the killer's equip): no shots yet; the self-test's tap rep.</summary>
    void ResetTap()
    {
        _tapAt.Clear();
        _testTap = _d.Test && _testFollowed && !_testHeld && !_scaffold;
        _tapFar = _testTap || Current is { } s && TapSpot(s.Me.Weapon, s.Me.Pos, s.Killer.Pos);
        if (!_testTap || Killer()?.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = TestTapHp;
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
    }

    /// <summary>His shot (OnFire): its time, on a tap spot.</summary>
    void NoteTap()
    {
        if (_tapFar) _tapAt.Add(Server.CurrentTime);
    }

    bool Held => TapGapMs(_tapAt) < TapGapS * 1000;

    /// <summary>A rep's final result (EndRep): a held kill is traded_held; the scaffold's count (Scaffold.cs).</summary>
    string Tapped(string result)
    {
        result = HeldKill(result);
        NoteScaffold(result);
        return result;
    }

    /// <summary>A kill in a held rep is none: traded_held.</summary>
    string HeldKill(string result)
    {
        if (result != "traded" || !Held) return result;
        _testHeld |= _d.Test;
        _d.Trace($"held: {TapGapMs(_tapAt)} ms between shots on a tap spot: no trade");
        return TradedHeld;
    }

    /// <summary>The flash's line in place of the usual one: a held rep's kill or loss, a slow follow-up's (Shots.cs);
    /// else null.</summary>
    string? TapText(string result) => result switch
    {
        TradedHeld or "lost" when Held => $"HELD: {TapGapMs(_tapAt)} ms between shots, tap every 0.25 s" + ScaffoldNote(),
        _ => AgainText(result),
    };

    /// <summary>The row's tap fields (LateFields).</summary>
    Dictionary<string, object?> TapRow()
    {
        var row = new Dictionary<string, object?> { ["tap_far"] = _tapFar, ["held"] = Held, ["tap_gap_ms"] = TapGapMs(_tapAt), ["scaffold"] = _scaffold };
        if (_d.Test) row["test_tap"] = _testTap;
        return row;
    }
}
