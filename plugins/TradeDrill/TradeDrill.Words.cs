// A result is one word and one number (idea 1798832736-2, after 1797711430-3): "TRADED 2.7" (cue to kill; Master.cs:
// "Slow 2.6" past the window), "NO SHOT 1.0" (seconds from seeing him to the window's end), "UNSEEN 5.0" (the
// window; "LEFT 55" where he was off the screen, Seen.cs), "LATE 5.0" (he shot, the window ran out) and, over a
// miss's line, "LATE 5.6" for a kill just after it (cue to kill, Late.cs). The split goes to his console:
// "saw 3.05, shot +0.47, kill +2.08". The rep and late_kill rows log "said", that sentence (coach.tradebig).
using System.Globalization;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    float? _lateShotS;  // his first shot after a miss, where he fired none in the window

    static string Word(string word, float s) => string.Create(CultureInfo.InvariantCulture, $"{word} {s:0.0}");

    float WindowS => _d.Session is { } ses ? Window(ses) : 0f;

    string NoShotText() => Word("NO SHOT", SinceCue() - (_sawS ?? 0f));

    /// <summary>A trade's or a miss's sentence on the HUD, for the row; else null.</summary>
    string? Said(string result) => result != "traded" && !result.StartsWith("missed") ? null : (TapText(result) ?? result switch
    {
        "traded" => TradedText(), "missed_unseen" => UnseenText(), "missed_noshot" => NoShotText(), _ => SightText(result),
    }).Split('\n')[0];

    /// <summary>Seen, first shot and kill, each after the one before; "" with none of the first two.</summary>
    string Split(float? killS)
    {
        var (parts, last) = (new List<string>(), 0f);
        foreach (var (name, at) in new[] { ("saw", _sawS), ("shot", _shotS ?? _lateShotS), ("kill", killS) })
        {
            if (at is not { } s) continue;
            var (t, format) = parts.Count == 0 ? (s, "0.00") : (s - last, "+0.00;-0.00");
            parts.Add($"{name} {t.ToString(format, CultureInfo.InvariantCulture)}");
            last = s;
        }
        return _sawS == null && _shotS == null && _lateShotS == null ? "" : string.Join(", ", parts);
    }
}
