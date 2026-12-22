// STILL shows how long he waited (idea 1797862536-3): review 1797862536 had 6 of 13 results a bare "STILL", which
// didn't tell him he waited 359 to 1220 ms after his tap before the shot. A still stop with a tap of the other key
// this rep (_tapMs, the row's tap_ms) now says "STILL 690 ms", tap to shot; with no tap it stays "STILL". It
// REPLACES the result sentence's word, one word and one number (no new line); the stop stays "still" (coach.strafestill).
namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    /// <summary>The still stop's sentence: the wait from his tap to the shot, when he tapped.</summary>
    string StillText() => _tapMs is { } t ? $"STILL {t:0} ms" : "STILL";
}
