// NadeDrill: lineups thrown from one standing spot, drilled as a set (review 1797593309: from
// Xbox, spot 30's blind throw reproduced spot 15's mid-doors smoke to 1.1 u; he remembers a throw
// but not which call it belongs to). coach.nadesets gives each lineup of a set its "set": where
// they stand, its call and its siblings (the others thrown from there), and coach.nadeplan serves
// a set one after another. Outside the call view the HUD and the start flash say "From Xbox:
// CT SPAWN"; a missed first throw (not shown) that burst within WrongR of a sibling's target is
// "wrong_lineup", the row names that sibling and the result says "you threw MID DOORS", in every
// view (Drift.cs Note). A sibling with no target (the self-test's) is taken at its last burst
// this session.
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed class LineupSet
{
    [JsonPropertyName("from")] public string From { get; set; } = "";
    [JsonPropertyName("call")] public string Call { get; set; } = "";
    [JsonPropertyName("siblings")] public List<Sibling> Siblings { get; set; } = new();
}

public sealed class Sibling
{
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    [JsonPropertyName("call")] public string Call { get; set; } = "";
    [JsonPropertyName("land")] public float[]? Land { get; set; }
}

public sealed partial class Spot
{
    /// <summary>The set this lineup is thrown in (coach.nadesets); null: alone at its spot.</summary>
    [JsonPropertyName("set")] public LineupSet? Set { get; set; }
}

public sealed partial class NadeDrill
{
    const float WrongR = 30f;   // units from a sibling's target: he threw that lineup
    readonly Dictionary<string, float[]> _bursts = new();   // label -> its last burst this session
    Sibling? _wrong;            // this throw's: the sibling whose lineup he threw

    /// <summary>At a throw's end, before its row: the sibling a missed first throw burst on (its
    /// why then starts "you threw MID DOORS"), else null.</summary>
    Sibling? Wrong(Spot s, float[]? land, bool landed, bool first)
    {
        (_wrong, _wrongLine) = (null, null);
        if (land == null) return null;
        if (!landed && first && !_shown && s.Set is { } t)
            _wrong = t.Siblings
                .Select(o => (o, at: o.Land ?? _bursts.GetValueOrDefault(o.Label)))
                .Where(x => x.o.Call != t.Call && x.at is { Length: 3 } && Throw.Dist(land, x.at!) <= WrongR)
                .OrderBy(x => Throw.Dist(land, x.at!)).Select(x => x.o).FirstOrDefault();
        if (!landed && first && !_shown) _wrong ??= Elsewhere(s, land);   // WrongCall.cs: any lineup of the session
        if (_wrong != null)
        {
            WrongCall(s, _wrong);
            _why = "you threw " + _wrong.Call + (_why != "" ? ", " + _why : "");
            _d.Trace($"wrong lineup: burst on {_wrong.Label}'s target");
        }
        _bursts[s.Label] = land;
        return _wrong;
    }

    /// <summary>"From Xbox: CT SPAWN" (", 1 of 6 ways" after it for a way, Ways.cs), else a way's
    /// "Smoke: Window, 1 of 6 ways" (none in the call view: he walks there from spawn).</summary>
    string SetCall(Spot s) => _view == "call" ? "" : s.Set is { } t ? $"From {t.From}: {t.Call}{WayOf(s)}" : WaysCall(s);

    /// <summary>The HUD's first line: the call alone, else the set's call over the spot.</summary>
    string Head(Spot s) => _view == "call" ? s.Callout ?? s.Label
        : (SetCall(s) is { Length: > 0 } c ? c + "\n" : "") + SpotLine(s);
}
