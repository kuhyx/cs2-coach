// StrafeFlow: no spots, so !skip (DrillCore Skip.cs) drops the cue he is on: not judged, no stop, no
// streak change; the next cue comes once "SKIPPED" is off the screen. Nothing to keep out of later sessions: the
// row's "label" is the cue ("stop 12, D"), its "skipped" the stop number.
using CounterStrikeSharp.API;
using DrillCore;

namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    (int, string, bool)? SkipAt() => _phase is Phase.Move or Phase.Stop or Phase.Rest ? (_n.Stops, $"stop {_n.Stops + 1}, {Name(_dir)}", _phase is Phase.Move or Phase.Stop) : null;

    bool SkipCue(int _)
    {
        _n.Again = 0;
        _judgedAt = null;  // the next cue's gap_ms: none, a skip came between (coach.strafeflowlevel)
        _last = "SKIPPED";
        Rest(Server.CurrentTime + Drill<Session>.SkippedS);  // no cue under the "SKIPPED" flash: at FirstCueS (1 s) it hid STOP
        return true;
    }
}
