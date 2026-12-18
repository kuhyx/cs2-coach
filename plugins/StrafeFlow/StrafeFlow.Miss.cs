// StrafeFlow: STOP only after he has reached speed (review 1797522918: MoveMinS 0.5 s from the cue
// was too short, his ~250 ms reaction plus ~300 ms to accelerate left him at 120-160 u/s at STOP, just
// under the 172 u/s it took, so 42 of his 110 stops were "no_move").
// At every level the run's hold (normal 0.2-0.8 s, fast and chain 0.3-0.8 s) starts when he first
// reaches AtSpeed of the gun's run speed (StrafeFlow.Level.cs). Not at speed MissS after the cue:
// the same cue again (the same key, its beep), and one {"result": "no_move"} row for the miss, not one
// per cue again; a miss is no stop (not in his stops, his clean %, his streak or his level window);
// the coach reports it apart as "cue missed". At speed and slower again by STOP (he let go before
// it) is a judged stop, "early", not clean.
// Self-test: the bot ignores the session's first cue, so the cue comes again once (a no_move row).
using CounterStrikeSharp.API.Core;

namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    const float MissS = 2f;  // not at speed this long after the cue: the cue again
    bool _missed;            // a no_move row was written since he last reached speed

    /// <summary>Not at speed by MissS: a no_move row (once until he reaches speed), the same cue again.</summary>
    void Missed(float now)
    {
        if (!_missed)
        {
            _n.Missed++;
            _d.Row(new Dictionary<string, object?>
            {
                ["result"] = "no_move", ["dir"] = Name(_dir), ["peak"] = Math.Round(_peak), ["missed"] = _n.Missed,
                ["after"] = _n.Stops, ["level"] = _n.Level, ["name"] = L.Name, ["clean"] = false,
            });
            _d.Trace($"cue missed ({Name(_dir)}, peak {_peak:0} u/s) after stop {_n.Stops}");
        }
        _missed = true;
        Say($"NO MOVE: hold {Name(_dir)} until STOP", 1.5f, now);
        Go(now);
    }

    /// <summary>Self-test: the bot stands through the session's first cue (it is missed).</summary>
    bool TestSkips() => _n.Missed == 0 && _n.Stops == 0 && _phase == Phase.Move;
}
