// PeekReplay: against an AWP or a Scout a win counts only with a short exposure, idea 1797601184-2 (review
// 1797601184: spot 5, M4 vs AWP, his 5 wins took 4.1 to 5.7 s and 7 to 11 shots, 3 of them body first, and
// his 4 losses came 2.4 to 3.1 s in: he won by soaking the AWP's misses, which a real AWPer won't give him).
// On a spot whose killer had an AWP or a Scout, every tick of the rep (the replay and the fight) on which the
// killer sees him (Game.Spotted(me, bot): he is spotted by the bot, as the replay's "saw you") adds to
// "exposed_s", up to the rep's end (his killing shot): summed over every time he is in view, so cover pauses
// the clock and a peek to bait the shot costs only its own time. A win with exposed_s over ExposedMaxS is
// "won_exposed" (a moving win stays won_moving): no counted win (Progress.Record clean false: it clears no
// spot and rests none, coach.peekpool), and the flash, the result line's slot (the HUD budget, CLAUDE.md),
// says "WON, in his scope 2.3 s: not counted. Jiggle, then burst" ("then shoot" with an AWP or Scout of his
// own). Every row: "exposed_s" (null on any other spot).
// Self-test (its session has no AWP spot): once a rep ended no_followup (PeekReplay.Follow.cs), the next rep staged
// for nothing else is timed as an AWP spot against TestExposedMaxS, until one ended won_exposed; its row says
// "test_expose" (coach.peekexpose).
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string WonExposed = "won_exposed";
    const float ExposedMaxS = 1.2f;      // in the AWPer's view longer than this, summed: the win doesn't count
    const float TestExposedMaxS = 0f;    // self-test: the staged rep's limit (any time in view)
    static readonly string[] Snipers = { "weapon_awp", "weapon_ssg08" };

    float? _exposeRep;    // the rep (its _repStart) the clock below is for
    float _exposeTick;    // the last tick counted
    float _exposedS;      // seconds in his view this rep
    bool _testExpose;     // self-test: this rep is timed as an AWP spot
    bool _testExposed;    // self-test: such a rep ended won_exposed

    /// <summary>A new rep (its first look after Place): the clock at 0, and whether the self-test stages it.</summary>
    void SyncExpose()
    {
        if (_exposeRep == _repStart) return;
        _exposeRep = _exposeTick = _repStart;
        _exposedS = 0;
        _testExpose = _d.Test && !TestAfk && !_testPush && !_testSpray && !_testSwap && !_testFollow && _testFollowed && !_testExposed;
    }

    /// <summary>The rep is timed: the killer had an AWP or a Scout (or the self-test's staged rep).</summary>
    bool Timed(Spot s) => Snipers.Contains(s.Killer.Weapon) || _testExpose;

    /// <summary>Every tick of a rep: the AWPer sees him, the clock runs.</summary>
    void Exposure(CCSPlayerController me, CCSPlayerController bot, Spot s, float now)
    {
        SyncExpose();
        var dt = now - _exposeTick;
        _exposeTick = now;
        if (Timed(s) && KillerSawMe(me, bot)) _exposedS += dt;
    }

    /// <summary>Longer in his view than the limit: a win of this rep is won_exposed.</summary>
    bool Exposed
    {
        get
        {
            SyncExpose();
            return _d.On("exposed") && Current is { } s && Timed(s) && _exposedS > (_testExpose ? TestExposedMaxS : ExposedMaxS);
        }
    }

    /// <summary>The flash for a won_exposed win.</summary>
    public static string ExposedText(double secs, string gun) =>
        $"WON, in his scope {secs:0.0} s: not counted\nJiggle, then {(Snipers.Contains(gun) ? "shoot" : "burst")}";

    string ExposedText() => ExposedText(_exposedS, Current?.Me.Weapon ?? "");

    /// <summary>The row's exposure fields (EndRep).</summary>
    Dictionary<string, object?> ExposeRow(string result)
    {
        SyncExpose();
        _testExposed |= _testExpose && result == WonExposed;
        var row = new Dictionary<string, object?> { ["exposed_s"] = Current is { } s && Timed(s) ? Math.Round(_exposedS, 2) : null };
        if (_d.Test) row["test_expose"] = _testExpose;
        return row;
    }
}
