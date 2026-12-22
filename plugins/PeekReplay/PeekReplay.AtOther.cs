// PeekReplay: a first shot at the wrong enemy says so, idea 1797867216-4 (review 1797867216: on Under A the two
// misses, "lost" and "spray_miss", were aimed 19-22° off the killer, at the other enemy, and their "first bullet"
// offsets, over 300 u high and left, were measured from the killer's head, so they said nothing about his aim at the
// man he shot). Builds on idea 1797709033580-0 (PeekReplay.Other.cs: first_target, killer_off_deg) and idea
// 1797710777-3 (PeekReplay.Early.cs, FirstOff.cs: the first bullet's headline and first_avg).
// HUD budget / one sentence: nothing added. A lost or spray_miss rep whose first shot went at the other enemy has
// "OTHER 19°" (killer_off_deg, his crosshair off the killer at the killer's first shot) as its one result line, in
// place of the first bullet's offset (or an early shot's, or the burst's count); its headline on his console is
// "LOST, your first shot went at the other enemy: 19° off your killer". The row keeps that bullet's first_off, but it
// is left out of the spot's first_avg (FirstOff.cs), and that rep's first_avg is null.
namespace PeekReplay;

public sealed partial class PeekReplay
{
    /// <summary>His first shot of the rep went at the other enemy.</summary>
    bool FirstAtOther => _firstTarget == "other";

    /// <summary>A lost or spray_miss rep whose first shot went at the other enemy.</summary>
    bool AtOther(string result) => FirstAtOther && result is "lost" or SprayMiss;

    /// <summary>Told, right after OtherTold: the headline of a lost or spray_miss rep shot first at the other enemy.</summary>
    string? AtOtherTold(string result) => !AtOther(result) ? null
        : $"{(result == SprayMiss ? "BURST MISSED" : "LOST")}, your first shot went at the other enemy"
          + (_killerOffDeg is { } k ? $": {k:0}° off your killer" : "");

    /// <summary>BigWord: its one word and number, "OTHER 19°" (no killer shot: the spot's count).</summary>
    string AtOtherWord() => $"OTHER {(_killerOffDeg is { } k ? $"{k:0}°" : _progress!.Heads)}";
}
