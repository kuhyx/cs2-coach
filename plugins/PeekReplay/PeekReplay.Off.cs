// PeekReplay: an off-script duel counts neither way (review 1797710335: rows 57 and 67, TRamp lap 2, had leashed 606
// and 350; the fight happened about 190 u from the spot's usual place, 10.4 s and 6.6 s into the rep: one win and one
// loss counted, and neither was the match duel). A duel (a result that is no timeout and no pause) whose rep pulled
// the killer back more than OffLeashTicks times (Leash.cs), or whose first sight of him (sight_at) is more than
// OffSightU from the spot's median sight_at over the map's earlier rows (the median the strafe drill's peeks spots
// use, coach.strafepeek), ends "off_script": no try of the spot (NoTry, coach.peekpool.AWAY), so Progress (the last 3)
// and the gate leave it out, the spot is served again, and its first sight is no data for the bias or the angle
// averages. The row keeps the duel's own result in "off_was" and the distance in "sight_off" (null with fewer than
// OffMinSights earlier sights of the spot). Judged here, at the rep's end, not in the coach: the plugin serves the next
// rep right then, and it holds the leash count and the sight; the median is read from results.jsonl once per map and
// grows with each on-script rep. HUD budget: no new line or flash; "Off script: ..." REPLACES the result line's text
// and the first-shot line is left off (as bot_stuck's). Self-test: after the stuck rep the next duel is judged off
// script with the pulls counted (TestOff), so the e2e sees one.
using System.Text.Json;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const string OffScript = "off_script";
    const int OffLeashTicks = 300;   // pulls in a rep: the fight was held at a leash, not the match duel
    const double OffSightU = 150;    // first sight this far from the spot's median sight_at
    const int OffMinSights = 3;      // earlier sights of the spot a median needs
    Dictionary<string, List<float[]>>? _offSights;  // label -> sight_at of the map's earlier on-script reps
    string? _offMap;
    string? _offWas;                 // the duel's own result, when this rep ended off_script
    double? _sightOff;               // first sight's distance from the spot's median, this rep
    bool _testOff, _testOffed;       // self-test: this rep is judged off script; one was

    /// <summary>A new rep (ResetStuck): the self-test judges the first duel after the stuck rep.</summary>
    void ResetOff()
    {
        _offWas = null;
        _sightOff = null;
        _testOff = _d.Test && _testStucked && !_testOffed;
    }

    /// <summary>Once per map: the earlier rows' sights per spot, not away or off script.</summary>
    void OffLoad()
    {
        if (_d.Session is not { } s || _offMap == s.Map) return;
        _offMap = s.Map;
        _offSights = new();
        foreach (var line in ReadRows())
            try
            {
                var r = JsonDocument.Parse(line).RootElement;
                if (Str(r, "map") != s.Map || Str(r, "result") is not { } res || NoTry(res)
                    || !r.TryGetProperty("sight_at", out var a) || a.ValueKind != JsonValueKind.Array || a.GetArrayLength() != 3) continue;
                var at = a.EnumerateArray().Select(v => v.ValueKind == JsonValueKind.Number ? v.GetSingle() : float.NaN).ToArray();
                if (at.All(float.IsFinite)) OffAdd(Str(r, "label") ?? "", at);
            }
            catch (JsonException) { }  // a torn line
    }

    void OffAdd(string label, float[] at) => (_offSights!.TryGetValue(label, out var l) ? l : _offSights[label] = new()).Add(at);

    static float Median(IEnumerable<float> v)
    {
        var a = v.OrderBy(x => x).ToArray();
        return a.Length % 2 == 1 ? a[a.Length / 2] : (a[a.Length / 2 - 1] + a[a.Length / 2]) / 2;
    }

    /// <summary>EndRep: the rep's result, or off_script when it was a duel that left the script.</summary>
    string OffJudge(string result)
    {
        OffLoad();
        if (!_d.On("off_script") || Current is not { } s || _offSights == null || result.StartsWith("timeout") || NoTry(result)) return result;
        if (_sightAt is { } at && _offSights.TryGetValue(s.Label, out var l) && l.Count >= OffMinSights)
            _sightOff = Math.Round(Math.Sqrt(Enumerable.Range(0, 3).Sum(i => Math.Pow(at[i] - Median(l.Select(p => p[i])), 2))), 1);
        if (_testOff && !_testOffed) { _testOffed = true; _leashed = Math.Max(_leashed, OffLeashTicks + 1); }
        if ((_leashed > OffLeashTicks && _aways.Count == 0) || _sightOff > OffSightU)  // a paused rep's pulls are his pause
        {
            _d.Trace($"off script: leashed {_leashed}, {_sightOff} u from the usual sight ({result})");
            _offWas = result;
            _stuck = true;  // no first-shot line (StopText)
            return OffScript;
        }
        if (_sightAt != null) OffAdd(s.Label, _sightAt);
        return result;
    }

    /// <summary>The result line's words (Told): the distance when the sight was off, else the leash.</summary>
    string OffText() => _sightOff > OffSightU ? $"Off script: fought {_sightOff:0} u from your usual spot, rep again"
        : "Off script: the bot was held back, rep again";

    /// <summary>The row's fields (LeashRow).</summary>
    Dictionary<string, object?> OffRow() => new() { ["off_was"] = _offWas, ["sight_off"] = _sightOff };
}
