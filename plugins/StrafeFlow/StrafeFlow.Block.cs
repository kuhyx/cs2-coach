// StrafeFlow: running into something is not a let-go (idea 1798649965-2: stop 22 was LET GO 16, from
// 198 u/s to under 73 within 16 ms of the key coming up, so most likely a wall or a prop; it still
// reset his run of 2 and counted toward the 40). At his own pace, speed that falls by more than
// BlockFall in one tick with no counter key down is not his doing: friction takes about 17 u/s a tick
// at full speed (215 x sv_friction 5.2 / 64). Such a run is not judged: _peak back to 0, the streak left
// alone, no stop counted; the rows' and end row's "blocked" counts them (coach.strafeflowblock).
// Only the run is watched: a tapped stop waiting for its judgement (Phase.Stop) is never dropped. The
// fall allowed grows with the game time passed (skipped ticks); after a hot reload the first tick has
// no earlier speed and judges nothing. Any other such cut (a landing, a teleport) is no let-go either.
// A glancing hit that takes under BlockFall a tick is not seen.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace StrafeFlow;

public sealed partial class Saved
{
    public int Blocked { get; set; }  // self pace: runs cut short by something, not judged (StrafeFlow.Block.cs)
}

public sealed partial class StrafeFlow
{
    const float BlockFall = 50f;  // u/s in one tick (64 a second)
    (float At, float V, PlayerButtons Keys)? _was;  // the last self-paced tick

    /// <summary>His speed fell too far since the last tick, the counter key up at both.</summary>
    bool Fell(float now, float v, PlayerButtons keys)
    {
        var fell = _was is { } w && w.V - v > BlockFall * MathF.Max(1, MathF.Round((now - w.At) * 64))
            && ((keys | w.Keys) & KeyOf(-_run)) == 0;
        _was = (now, v, keys);
        return fell;
    }

    /// <summary>His run was cut short: not judged; counted if it had been at speed.</summary>
    void Block(Session s)
    {
        if (_peak >= AtSpeed * s.Top) _d.Trace($"blocked ({_peak:0} u/s): not judged, {++_n.Blocked} so far");
        _peak = 0;
        PromptPause();
    }
}
