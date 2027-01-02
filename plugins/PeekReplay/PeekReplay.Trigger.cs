// PeekReplay: the trigger clock, idea 1797710777-1 (review 1797710777: his time from sight to shot was 0.58 to
// 0.68 s on spot 5 (about 1000 u) and 1.03 to 1.08 s on spot 6; on spot 5 rep 7 the bot killed him 0.44 s after
// sight with no shot from him; he won most of these because the bot was slow). Ports the crosshair drill's
// idea 1797509079-2. Every rep row logs "trigger_s": his first shot's game time less his first sight of the
// bot's (sight_gt, shot_gt: the head trace of PeekReplay.Sight.cs; 0 for a shot before the sight), null with no
// sight or no shot, and "trigger_max_s": the most a win may take, max(TriggerMinS, the bot's first shot less his
// sight: the bot was shooting by then, so a slower shot won by its slowness; no bot shot: TriggerMinS, but then the
// win is never slow, idea 1798881527-0: he killed before the killer fired; the staged self-test rep aside). A win
// over it is "won_slow_trigger": no counted win (Progress.Record clean false: it clears no spot, a loss in the last 3,
// Recent.cs), but no loss in a row (as won_moving). Priority among the wins: won_moving, won_exposed, then
// won_slow_trigger. HUD budget (CLAUDE.md): the won_slow_trigger headline replaces "WON, head first" ("WON, slow trigger
// 0.62 s: not counted"), and every other rep's existing first-shot line gains a tail, "standing still, fired
// 0.62 s after sight": no new line, no flash. The median trigger_s per spot is coach.peektrigger's (score, review).
// The one big result says why it was slow (idea 1797866339-4; review 1797866339: "SLOW 0.59" didn't, and on 5 of the 9
// slow Topof Mid reps the crosshair started 5.5 to 9.2° to one side): the bot's head SlowYawDeg or more to one side of
// his crosshair at first sight (sight_dyaw, PeekReplay.Offset.cs: + the head LEFT) makes the headline "WON, he came 9°
// LEFT of your crosshair: slow trigger 0.51 s, not counted", so BigWord reads "LEFT 9°", not "SLOW 0.51"; the seconds
// stay on his console and in trigger_s.
// Self-test: no rep is slow (TestTriggerMaxS) except one staged once every other staging was played (TestAll, before
// the later laps: the self-test's clock is a cap, a rep staged last may never come): the next rep, until one is won, has the limit TestSlowMaxS, so its win is won_slow_trigger ("test_trigger").
namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string WonTrig = "won_slow_trigger";
    const float TriggerMinS = 0.45f;     // a win with a first shot this soon after sight always counts
    const double SlowYawDeg = 4;         // a slow win whose head came this far to one side: the pre-aim was the cause
    const float TestTriggerMaxS = 99f;   // self-test: no rep is slow...
    const float TestSlowMaxS = -1f;      // ...but the staged one: every win is
    float? _trigRep;                     // the rep (its _repStart) _testTrig is for
    bool _testTrig, _testRest, _testTrigged;  // self-test: this rep is staged; all else covered; one ended won_slow_trigger

    /// <summary>A new rep: whether the self-test stages it (after every other staging, TestCovered).</summary>
    void SyncTrig()
    {
        if (_trigRep == _repStart) return;
        _trigRep = _repStart;
        _testTrig = _d.Test && TestAll && !_testTrigged;
    }

    /// <summary>His first sight to his first shot, seconds (not under 0), null with either missing.</summary>
    double? TriggerS => _sightGt is { } a && TriggerShotGt is { } b ? Math.Round(Math.Max(0f, b - a), 2) : null;

    /// <summary>The most a win's trigger may take (rounded as the row).</summary>
    double TriggerMax()
    {
        SyncTrig();
        if (_d.Test) return _testTrig ? TestSlowMaxS : TestTriggerMaxS;
        return Math.Round(_botShotGt is { } bot && _sightGt is { } a ? Math.Max(TriggerMinS, bot - a) : TriggerMinS, 2);
    }

    /// <summary>His trigger took longer than the limit and the killer had fired (or the self-test staged this rep): a
    /// win of it is won_slow_trigger (not while he fought the other man). TriggerMax first: it sets _testTrig.</summary>
    bool SlowTrigger => _d.On("slow_trigger") && !OtherFight && TriggerS is { } t && t > TriggerMax() && (_botShotGt != null || _testTrig);

    /// <summary>The flash's headline of a won_slow_trigger.</summary>
    string TriggerText() => _sightDyaw is { } y && Math.Abs(y) >= SlowYawDeg
        ? $"WON, he came {Math.Abs(y):0}° {(y > 0 ? "LEFT" : "RIGHT")} of your crosshair: slow trigger {TriggerS:0.00} s, not counted"
        : $"WON, slow trigger {TriggerS:0.00} s: not counted";

    /// <summary>The tail of the first-shot line (StopText): when he fired after sight.</summary>
    string TriggerTail() => TriggerS is { } t ? $", fired {t:0.00} s after sight" : "";

    /// <summary>The row's trigger fields (SightRow).</summary>
    Dictionary<string, object?> TriggerRow(string result)
    {
        var max = TriggerMax();
        _testTrigged |= _testTrig && result == WonTrig;
        var row = new Dictionary<string, object?> { ["trigger_s"] = TriggerS, ["trigger_max_s"] = max };
        if (_d.Test) row["test_trigger"] = _testTrig;
        AtKillerRow(row);  // PeekReplay.AtKiller.cs
        return row;
    }
}
