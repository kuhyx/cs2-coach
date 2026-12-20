// Which spots get a placement rep (idea 1797606364-2; review 1797606364: spot 15 failed height 14
// times in 17 reps, always 78-136 u LOW, and spot 6 went 14 of 14 LOW; the bias readout and the
// head-height line did not move either). A spot whose last Last judged heights all lie on one side
// of his head and average more than Times x their band is stuck: its next reps are place reps
// (XhairReplay.Place.cs: he stands frozen, the clock starts once he holds his crosshair in the band
// for HoldS). The mode ends after Keep kept place reps in a row, and the heights start over (a
// place rep's own height is not counted). A test lap's rep takes no part. coach.xhairplace replays
// the rule on the rows and gives the spot's state from before the session (Spot.Place).
using System.Text.Json.Serialization;

namespace XhairReplay;

/// <summary>One spot's place state: the mode, its kept reps in a row, the last judged heights
/// (units, + too high) and the band on the side each missed by.</summary>
public sealed class PlaceState
{
    [JsonPropertyName("on")] public bool On { get; set; }
    [JsonPropertyName("kept")] public int Kept { get; set; }
    [JsonPropertyName("h")] public List<float> H { get; set; } = new();
    [JsonPropertyName("band")] public List<float> Band { get; set; } = new();
    [JsonPropertyName("side")] public List<float> Side { get; set; } = new();  // PlaceSide.cs
    [JsonPropertyName("deg")] public List<float> Deg { get; set; } = new();
}

public sealed class Places
{
    public const int Last = 5, Keep = 2;
    public const float Times = 2f, HoldS = 0.5f, CapS = 20f;

    List<PlaceState> _s;

    public Places(IEnumerable<PlaceState?> from) => _s = from.Select(Copy).ToList();

    static PlaceState Copy(PlaceState? p) => new() { On = p?.On ?? false, Kept = p?.Kept ?? 0, H = p?.H.ToList() ?? new(), Band = p?.Band.ToList() ?? new(),
        Side = p?.Side.ToList() ?? new(), Deg = p?.Deg.ToList() ?? new() };

    public bool On(int i) => _s[i].On;

    /// <summary>Last heights all one side of the head, their mean over Times x the mean band.</summary>
    public static bool Stuck(IReadOnlyList<float> h, IReadOnlyList<float> band) =>
        h.Count >= Last && band.Count == h.Count && (h.All(x => x < 0) || h.All(x => x > 0))
        && h.Average(x => Math.Abs(x)) > Times * band.Average();

    /// <summary>A rep at spot i is over. `placed`: it was a place rep; `kept`: judged and kept;
    /// `h`, `band`: its judged height and the band on its side (null: not judged, or a test lap's);
    /// `side`, `deg`: its side error and degrees off at first sight (PlaceSide.cs; null: none).</summary>
    public void Played(int i, bool placed, bool kept, float? h, float? band, float? side = null, float? deg = null)
    {
        var p = _s[i];
        if (placed)
        {
            p.Kept = kept ? p.Kept + 1 : 0;
            if (p.Kept < Keep) return;
            p.On = false;
            p.Kept = 0;
            p.H.Clear();
            p.Band.Clear();
            p.Side.Clear();
            p.Deg.Clear();
            return;
        }
        PlaceSide.Add(p.Side, side);
        PlaceSide.Add(p.Deg, deg);
        if (h is { } x && band is { } b)
        {
            p.H.Add(x);
            p.Band.Add(b);
            if (p.H.Count > Last)
            {
                p.H.RemoveAt(0);
                p.Band.RemoveAt(0);
            }
        }
        if (!p.On && (Stuck(p.H, p.Band) || PlaceSide.Leans(p.Side) || PlaceSide.Wide(p.Deg)))
        {
            p.On = true;
            p.Kept = 0;
        }
    }

    /// <summary>The band on the side a height missed by: the one the rule compares it with.</summary>
    public static float Side(float h, (float Lo, float Hi) band) => h < 0 ? -band.Lo : band.Hi;

    public List<PlaceState> Save() => _s;
    public void Load(List<PlaceState>? k)
    {
        if (k?.Count == _s.Count) _s = k;
    }
}
