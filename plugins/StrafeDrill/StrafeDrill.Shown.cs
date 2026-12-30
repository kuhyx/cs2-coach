// When the bot showed, and the shots before it (idea 1798650060-7: his key log said 30.2 % counter-strafed, the drill
// 0 %; the two fastest stops, 6 and 27 ms, were clicks while "Tap, click" was still up and no bot was there). OnFire
// only judges a shot once the bot has shown, but the review's key log took every click on the map. Each rep row now
// has "shown_t", the unix time the bot showed (null: it never did); the row's "t" is the rep's end already, as EndRep
// writes the row at once. coach.strafeshown counts only the clicks from shown_t to t. "early_shots" is the shots he
// fired since the last row while he waited for the bot; their sum goes to his console once, at the session's end
// (kept over a hot reload). The HUD shows nothing new.
// Self-test: the bot playing me fires once before the first bot shows (TestEarly).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Core.Attributes.Registration;
using DrillCore;

namespace StrafeDrill;

public sealed partial class Tally
{
    /// <summary>His shots before the bot showed, this session (kept over a hot reload).</summary>
    public int Early { get; private set; }

    int _earlyRow;  // ...since the last row

    public void EarlyShot() => (Early, _earlyRow) = (Early + 1, _earlyRow + 1);

    /// <summary>The ones since the last row, then counted anew.</summary>
    public int EarlyTake()
    {
        var n = _earlyRow;
        _earlyRow = 0;
        return n;
    }
}

public sealed partial class StrafeDrill
{
    /// <summary>A shot while he waits for the bot: counted, never judged (OnFire judges Live and Fight only).</summary>
    [GameEventHandler]
    public HookResult OnEarlyFire(EventWeaponFire e, GameEventInfo info)
    {
        if (_phase == Phase.Wait && _d.IsMe(e.Userid) && !e.Weapon.Contains("knife")) _tally?.EarlyShot();
        return HookResult.Continue;
    }

    /// <summary>The rep row's fields: when the bot showed (unix time, as the row's t) and the shots before it.</summary>
    IEnumerable<KeyValuePair<string, object?>> ShownRow() => new Dictionary<string, object?>
    {
        ["shown_t"] = _shownAt is { } at ? Math.Round(DrillKit.Now() - (Server.CurrentTime - at), 3) : null,
        ["early_shots"] = _tally?.EarlyTake() ?? 0,
    };

    /// <summary>Finish: his console gets the session's shots before the bot showed, if any.</summary>
    void EarlyEnd()
    {
        if (_tally is { Early: > 0 and var n }) _d.Console($"shots before he showed: {n}, not in the counter-strafe number");
    }

    bool _testEarly;  // self-test: the early shot was fired

    /// <summary>Self-test, Wait: one shot in the name of the bot playing me (a weapon_fire event, as TestFire).</summary>
    void TestEarly(CCSPlayerController me, Spot s)
    {
        if (_testEarly) return;
        _testEarly = true;
        _d.Trace("test: the bot playing me fires before he shows");
        var e = new EventWeaponFire(true) { Weapon = s.Me.Weapon };
        e.Userid = me;
        e.FireEvent(false);
    }
}
