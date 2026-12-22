// PeekReplay: his crosshair height bias per spot (idea 1797684198-3, review 1797684198: on Upper Tunnel with the
// P250 his crosshair was too high as the bot came up the stairs, about half a body above the head). Each rep row
// logs "sight_on_deg" (how close counts as on the head at that distance, Aim.OnDeg's formula in XhairReplay) and
// "bias" [mean sight_dpitch, reps] of this spot's reps in the session so far, this one included; a head-first
// rep whose |sight_dpitch| is under sight_on_deg is left out (it was on the head: no bias to read). HUD budget:
// no new line or flash. After a "lost" rep, or a win with the body first, the headline's own words carry the
// mean ("LOST, crosshair avg 1.8° HIGH here: aim lower"), from 3 counted reps on and at BiasShowDeg or more.
using System.Text.Json;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const double BiasShowDeg = 1;  // a mean under this is no bias to tell
    const int BiasMinReps = 3;     // counted reps of the spot before it is told
    double? _sightOnDeg;           // set at first sight (SightOffset)
    Dictionary<string, (double Sum, int N)>? _bias;
    string? _biasKey;
    (double Mean, int N)? _biasNow;  // this spot's, after this rep (BiasRow)

    /// <summary>Degrees off the head's middle that still count as on the head at dist units: the head plus a hair,
    /// within 0.4 to 2.5 (the same as XhairReplay's Aim.OnDeg).</summary>
    static double OnDegAt(double dist) => dist <= 0 ? 2.5 : Math.Clamp(Math.Atan((4.5 + 3) / dist) * 180 / Math.PI, 0.4, 2.5);

    static bool BiasCounts(bool? head, double dpitch, double onDeg) => !(head == true && Math.Abs(dpitch) < onDeg);

    /// <summary>Each rep's start (ResetSight): the session's earlier reps once per session and map, so a hot
    /// reload loses none.</summary>
    void BiasStart()
    {
        _sightOnDeg = null;
        if (_d.Session is not { } s || _biasKey == s.Id + "|" + s.Map) return;
        _biasKey = s.Id + "|" + s.Map;
        _bias = new();
        _aim = new();  // PeekReplay.Aim.cs
        foreach (var line in ReadRows())
            try
            {
                var r = JsonDocument.Parse(line).RootElement;
                if (Str(r, "map") != s.Map || Str(r, "result") is not { } res || NoTry(res) || Num(r, "sight_dpitch") is not { } p)
                    continue;
                AimAdd(Str(r, "label") ?? "", p);  // every session's: a spot's last reps
                if (Str(r, "session") == s.Id && Num(r, "sight_on_deg") is { } od)
                    BiasAdd(Str(r, "label") ?? "", p, od, r.TryGetProperty("head_first", out var h) && h.ValueKind == JsonValueKind.True);
            }
            catch (JsonException) { }  // a torn line
    }

    void BiasAdd(string label, double dpitch, double onDeg, bool? head)
    {
        if (!BiasCounts(head, dpitch, onDeg)) return;
        var (sum, n) = _bias!.GetValueOrDefault(label);
        _bias![label] = (sum + dpitch, n + 1);
    }

    /// <summary>The rep's row fields (EndRep, via SightRow): folds this rep into its spot's mean.</summary>
    Dictionary<string, object?> BiasRow(string label, string result)
    {
        if (_bias != null && !NoTry(result) && _sightDpitch is { } p && _sightOnDeg is { } od) BiasAdd(label, p, od, _firstHead);
        _biasNow = _bias != null && _bias.TryGetValue(label, out var t) ? (Math.Round(t.Sum / t.N, 1), t.N) : null;
        return new()
        {
            ["sight_on_deg"] = _sightOnDeg is { } d ? Math.Round(d, 2) : null,
            ["bias"] = _biasNow is { } b ? new[] { b.Mean, b.N } : null,
        };
    }

    /// <summary>The headline of a lost rep or a body-first win (Told): its words plus the spot's height bias.</summary>
    string? BiasTold(string result, bool? head, bool oneShot)
    {
        var lost = result == "lost";
        if (!lost && !(result == "won" && !Swapped && head != true && !oneShot) || _biasNow is not { N: >= BiasMinReps } b
            || Math.Abs(b.Mean) < BiasShowDeg) return null;
        return (lost ? "LOST" : "WON, body first: not counted") + $", crosshair avg {Math.Abs(b.Mean):0.0}° "
            + (b.Mean > 0 ? "HIGH here: aim lower" : "LOW here: aim higher");
    }
}
