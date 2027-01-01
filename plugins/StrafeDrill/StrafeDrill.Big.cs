// One big sentence on the HUD (kuhy, 2026-12-20: "there should be at most one sentence at all times in ALL DRILLS
// EVERYWHERE, and the font size should be MUCH BIGGER, see how trade your mate managed that"; idea 1797711430-3,
// the trade drill's DrillCore OneSentence + BigHud). The screen holds one short sentence in big text under the
// crosshair, never two: before he comes the block's task ("Strafe A-D, tap the other key, shoot", the W block's
// "W: walk forward, tap S, shoot"), nothing in the fight itself, then the rep's result through the pause (one word
// and one number: "COUNTER 85 ms", "EARLY 30 ms", "MOVING +12 u/s"), "PAUSED: strafe A-D to go on" while away, "Session over:
// 62% counter-strafed" at the end. The time left, the footer's rates, the result's detail (speed, limit, over,
// early, tap) go to his console (Drill.Console) at each rep's end. The rep row logs "hud_result" (the result's
// sentence) and "hud_lines" (the most lines the HUD showed since the last rep: 1); coach/strafebig.py checks them.
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    /// <summary>The HUD's one sentence while no flash is up ("" in the fight: the bot is the cue).</summary>
    string HudBody()
    {
        if (_tally == null || Current == null) return "StrafeDrill: no lost duels with a trace on this map yet";
        if (_phase == Phase.Done) return GoalDone() ?? (_tally.CounterPct == "-" ? "Session over" : $"Session over: {_tally.CounterPct} counter-strafed");
        if (_phase == Phase.Away) return AwayHud();
        return _phase is Phase.Live or Phase.Fight ? "" : Task;
    }

    /// <summary>A rep's end: what the HUD left out, on his console.</summary>
    void ConsoleLine(Spot s, string result) => _d.Console(
        $"spot {_tally!.Current + 1} {s.Label}: {result}, speed {(_speed is { } v ? $"{v:0}" : "-")}/{s.Limit:0} u/s, stop {_stop ?? "-"}"
        + (_over is { } o ? $", over +{o:0}" : "") + (_earlyMs is { } e ? $", {e:0} ms early" : "") + (_tapMs is { } t ? $", tap {t:0} ms" : "") + FollowText()
        + HoldText()
        + $" | {_tally.Footer(_d.SecondsLeft())}");

    /// <summary>The rep row's HUD fields: the result flashed through the pause (its sentence), the lines counted start again.</summary>
    Dictionary<string, object?> BigRow(string result, bool? moving)
    {
        var shown = _d.Flash(FinishHud(result) ?? SprayHud(result) ?? ReleasedHud(moving) ?? Result(result, moving), PauseS);
        var row = new Dictionary<string, object?> { ["hud_result"] = shown, ["hud_lines"] = _d.ShownLines };
        _d.ResetShown();
        return row;
    }
}
