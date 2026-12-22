// Self-test staging that cannot miss (the e2e of the late tap failed twice on it, sessions 1797947111 and
// 1797947353). The unfinished rep of idea 1797772856-2 was staged only at a plain A-D spot (no close pistol,
// peeks or seed spot, no W rep), in the test map only spot 3, which came up 2 or 3 times a run and is now the
// spot the unseen staging parks (idea 1797772856-3); a rep there could end with no follow-up shot at all and
// still use up the staging. Now any rep may be the one (not a close pistol spot, not the burst rep, not the
// staged late or unseen rep), decided at the follow-up shot itself, and it stays staged until a rep with a
// follow-up shot really ends "unfinished". A staged rep ends unfinished, never timeout_unseen, so it parks nothing.
// And when the fight starts the bot playing me lets go of its keys: the judge now takes that as his keys let go
// that very tick, so a shot before the next tick's sample still has its up_ms (it was null at a release).
using CounterStrikeSharp.API;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    /// <summary>Self-test, at the follow-up shot: this rep ends unfinished (the bot playing me dies right after).</summary>
    bool TestFollowHere() => _d.Test && !_testFollowed && Current is { ClosePistol: false } && !_testBurst && _testLate != true && !TestUnseen;

    /// <summary>Engage: the bot playing me fights on its own, its keys let go now, for the judge too (KeyUp).</summary>
    void TestLetGo()
    {
        _testKeys = 0;
        if (!_d.Test) return;
        KeyUp(0, Server.CurrentTime);
        _keys = 0;
        TestLateEngage(Server.CurrentTime);  // a staged late rep holds fire (StrafeDrill.LateTest.cs)
    }
}
