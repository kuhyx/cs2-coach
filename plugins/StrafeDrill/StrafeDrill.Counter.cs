// What COUNTER means, on every spot (idea 1797861631-3): the other key tapped within CounterS (150 ms, idea
// 1797518682-0) before the shot; on a peeks spot (counter_only) its press must also be within PeekCounterS of letting
// go of his key (PeekCounter, StrafeDrill.Peek.cs). Review 1797861631 row 90: a peeks spot said "COUNTER 254 ms" where
// any other spot calls a 254 ms tap RELEASED; such a tap is now a release, so Late names it "LATE 254 ms".
// HUD: no new line; the result word is COUNTER, RELEASED or LATE as before.
namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    /// <summary>A counter-strafe: tapped within CounterS before the shot, and on a counter-only spot within PeekCounterS of the release.</summary>
    bool Countered(float now, bool only) => now - _tapAt <= CounterS && (!only || PeekCounter());
}
