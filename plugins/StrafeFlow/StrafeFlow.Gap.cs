// StrafeFlow: the gap between letting go of the run key and the tap (review 1797611987: the fault is
// that gap, about 40-90 ms early on and over 130 ms by the end; the HUD only said ms from the tap).
// At his own pace each stop row says:
//   gap_ms      the counter key down minus the run key up, in ms; negative: the counter key went
//               down first (an overlap, good). null: no counter tap (a let_go). A cue row's gap_ms is
//               the cue gap (StrafeFlow.Level.cs), so read it with the row's "pace".
//   release_ms  the run key up to under the limit (null: never under, or the key was never read up)
// HUD budget (kuhy, 2026-12-18): no new line. The result's one number is the gap, "LATE 140" (a clean stop
// says its streak, "STREAK 3"; a slow one its ms from the tap, "SLOW 210"; a let-go its release_ms, "LET GO
// 240"; Words, review 1797861550). That one big sentence (Big.cs) takes the gap's color: green up to GapGreenMs,
// yellow up to GapYellowMs, red above (a let-go: red). The end screen adds the median gap per
// TrendEvery stops under the ms trend, and the end row "gap_trend_ms" (coach.strafeflowgap).
// The result line ends with the gap target, "✓79" or "✗79" (StrafeFlow.Target.cs).
using System.Drawing;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace StrafeFlow;

public sealed partial class Saved
{
    public List<int?> Gaps { get; set; } = new();  // each self stop's gap_ms (null: no tap), the end's gap trend
}

public sealed partial class StrafeFlow
{
    const int GapGreenMs = 32;   // a gap up to this: green, and a roll (Peak.cs): 2 ticks of 15.625 ms (review 1797861550)
    const int GapYellowMs = 80;  // up to this: yellow, above it red

    int? _tapGapMs, _releaseMs;  // the judged self stop's gap and release
    Color _gapColor = Color.White;  // the streak's color: its last gap's

    /// <summary>After his tap: the run key's release, when it was still held at the tap (an overlap).</summary>
    void GapWatch(PlayerButtons keys, float now)
    {
        if (_releaseAt == null && (keys & KeyOf(_dir)) == 0) _releaseAt = now;
    }

    static Color GapShade(int? gap) => gap is null or > GapYellowMs ? Color.Red : gap <= GapGreenMs ? Color.Lime : Color.Yellow;

    /// <summary>A self stop's gap and release, the streak's color, and what the HUD says.</summary>
    string Gapped(string result, int? ms, float now)
    {
        static int? Span(float? a, float? b) => a is { } x && b is { } y ? (int)Math.Round((y - x) * 1000) : null;
        _tapGapMs = Span(_releaseAt ?? (_counterAt == null ? null : now), _counterAt);  // never up by now: held through
        _releaseMs = _releaseAt is { } r && _underAt is { } u && u >= r ? Span(r, u) : null;
        _n.Gaps.Add(_tapGapMs);
        _gapColor = GapShade(_tapGapMs);
        return Words(result, ms) + Aimed(_tapGapMs);  // Target.cs
    }

    /// <summary>The self stop's sentence, one word and one number (review 1797861550): "STREAK 3" after a clean
    /// stop, "LATE 62" (the gap), "SLOW 210" (tap to under the limit), "LET GO 240" (its release_ms).</summary>
    string Words(string result, int? ms)
    {
        var n = result switch { "clean" => _n.Streak, "slow" or "late" => ms, "let_go" => _releaseMs, _ => _tapGapMs };
        var word = result switch { "clean" => "STREAK", "late_tap" => "LATE", "late" => "NO STOP", _ => result.Replace('_', ' ').ToUpperInvariant() };
        return n is { } x ? $"{word} {x}" : word;
    }

    /// <summary>The median of each TrendEvery in turn (null: none of them had one).</summary>
    static List<int?> Medians(IEnumerable<int?> ms) => ms.Chunk(TrendEvery).Select(c => c.OfType<int>().Order().ToList())
        .Select(c => c.Count == 0 ? (int?)null : c.Count % 2 == 1 ? c[c.Count / 2] : (c[c.Count / 2 - 1] + c[c.Count / 2]) / 2)
        .ToList();

    /// <summary>The end screen's second trend line: his median gap per TrendEvery stops.</summary>
    string GapLine() => _n.Gaps.Any(g => g != null)
        ? $"\ngap to the tap, per {TrendEvery}: " + string.Join(" > ", Medians(_n.Gaps).Select(m => m?.ToString() ?? "-")) : "";
}
