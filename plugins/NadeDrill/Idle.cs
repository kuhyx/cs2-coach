// NadeDrill: his time with no input, for the session (review 1797596074: on spot 3 his view stood
// still from 111.6 s to 260.4 s of the video; the throw's clock waited (NadeDrill.Stuck.cs, 64.3
// "secs"), but the HUD's session clock ran on and the 5-minute session ended "timeup" on 3 first
// throws). The session's minutes are the coach's active ones (DrillCore Played.cs, minutes with
// his input), so an idle minute is not counted and the session waits too; here the HUD shows
// "PAUSED (no input): move to resume" in place of the countdown, which would run on to the
// minute's end and jump back, and every row and the end row ("complete" or "timeup") carry
// "idle_s": the session's seconds with no input so far (from his last input; the scoreboard is not
// idle), kept across a hot reload (Tally.IdleS). The review reports the time lost (coach.nadereview).
using CounterStrikeSharp.API;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    /// <summary>The session's idle seconds so far, a pause going on included.</summary>
    double IdleTotal()
    {
        var now = Server.CurrentTime;
        var on = _awayFrom is { } from && _awayWhy == "idle" ? now - from : 0f;
        return Math.Round((_tally?.IdleS ?? 0) + on, 1);
    }

    /// <summary>Paused: one line in place of the throw's and the countdown, the score kept.</summary>
    string AwayHud(float now) => (_awayWhy == "idle" ? "PAUSED (no input): move to resume" : "PAUSED (scoreboard open): let go of it to resume")
        + (now - _awayFrom >= RestartS ? ", this throw again" : "");   // one sentence: the score on his console (NadeDrill.Big.cs)
}
