// NadeDrill: an edge landing with the aim right says where he stood (review 1797771266: Close &
// Fence's test throw had dpitch 0.0 and dyaw 0.2, inside his landed box, and still landed 94.7 u
// off as an edge; that reset his blind run, and the HUD's second line was empty, Edge.Fix names no
// aim error of 0.5° or less). Builds on StandOff.cs's feet check (the why's "STOOD 20 u AHEAD of
// the spot ring", feet over StandOff.Say u off a standing or crouching lineup's Pos at the release).
// An edge landing whose aim is right, both axes inside the box of the lineup's centred landings
// (LandBox.cs, LandBox.CentredMin or more of them), or with fewer of them within Edge.Min of the book
// angle on both, and whose why has that STOOD part, says on the line an edge landing's fix takes
// (Drift.cs Note, a call's too): "aim was right, STOOD 20 u AHEAD of the spot ring". The line above
// it already says "EDGE · 95 off", so the distance is not said twice. The row's "edge" is that line,
// its "stand_off" [dx, dy] where his feet were (StandOff.cs). It comes before Edge.NearMiss's line.
// coach.nadeedgestood mirrors it. Self-test: the straight-up flash copy (coach.nadeselfflash FACE)
// lands about 178 u off, an edge with the aim exact; on its retest (not a learn throw, so its
// self_blind_s check is untouched) the bot is moved StandOff.TestLeft u left before the release.
namespace NadeDrill;

public static class EdgeStood
{
    public const string Right = "aim was right, ";
    public const string Test = " (face flash) (learn)";   // coach.nadeselfflash FACE

    /// <summary>His aim `aim` ([dpitch, dyaw], 0.1°) is right: inside the box of `centred`, or with
    /// fewer than LandBox.CentredMin of them, within Edge.Min of the book angle on both axes.</summary>
    public static bool AimRight(IReadOnlyList<double[]>? centred, double[] aim) =>
        LandBox.Fix(centred, aim, LandBox.CentredMin) is { } box ? box == StandOff.Ok : Edge.Fix(aim) == null;

    /// <summary>The STOOD part of a why (StandOff.Text), null: his feet were on the spot.</summary>
    public static string? Part(string why) => why.Split(", ").FirstOrDefault(p => p.StartsWith(StandOff.Word));
}

public sealed partial class NadeDrill
{
    /// <summary>Graded's line for an edge landing with the aim right and his feet off (see the file); null: none.</summary>
    string? EdgeStoodLine(bool landed, double[]? aim, Spot s) =>
        landed && !_centred && aim != null && _feet != null && EdgeStood.Part(_why) is { } p
        && EdgeStood.AimRight(_centAim.GetValueOrDefault(s.Label), aim) ? EdgeStood.Right + p : null;

    /// <summary>Self-test: the FACE copy's retest is thrown with the bot off the spot (StandOff.cs FeetAt).</summary>
    bool EdgeStoodTest(Spot s) => s.Label.EndsWith(EdgeStood.Test) && _tally is { Retesting: true };
}
