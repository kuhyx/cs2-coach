// NadeDrill: after a missed throw from the exact angles the marks come next, not a blind try (review
// 1798456040: Inside Connector, Window from Cart, Apartments Window and Jungle&Connector each missed their
// first shown throw; the next try was blind and missed 4 of 4, 154 to 234 u off. In his ladder sessions up to
// 2026-12-28 the blind try landed 3 of 17 after a shown miss, 20 of 30 after a shown landing).
// A shown throw used to move no level, so a lineup he had never seen land stayed at "blind". Now a shown
// miss at "blind" goes to "hints", the rung a blind miss goes to, its landings in a row from 0; a shown
// landing still leads to the blind try, his own ladder (Tally.Level). A void learn throw that is repeated
// (LearnVoid.cs) and a view fault (Placed.cs) never get here; a void one that goes on after Tally.MaxVoids
// counts as the throw it is. A retest or a comeback has its own rungs (Retest.cs, Comeback.cs).
// coach.nadeshown checks the self-test's rows.
namespace NadeDrill;

public sealed partial class Tally
{
    /// <summary>Record's, a shown throw: a big miss's exact try (Help.cs) leads to the marks, landed or
    /// not; at "blind" only a miss does.</summary>
    void ShownThrow(bool landed)
    {
        if (Level == "learn") Level = "hints";
        else if (Level == "blind" && !landed) (Level, Streak) = ("hints", 0);
    }
}
