// NadeDrill: a wrong lineup is caught by where it burst, not where he stood (review 1797769308:
// on the Up Balcony call he threw Cart's Mid flash from 2742 u away; it burst 13 u from Mid's
// target, but Sets.cs only knows the siblings thrown from his spot, so the row said "missed",
// 1895 u off). A missed first throw (or a retest's) that burst inside another lineup's ring of
// the session (its spots, spares and previews), or within WrongU of its target, is "wrong_lineup"
// on it: same nade, not target_suspect, and its target off this one's by more than both rings
// (rings that touch: a plain miss of one would read as the other). The one big result sentence
// becomes "WRONG CALL: that was MID FROM CART" (a set sibling's the same); the row's why still says "you threw MID FROM CART". The miss counts for
// the called lineup. The next PairLaps blind laps serve the two one after the other as calls
// (rows "pair_call": true), so he has to tell them apart. Kept across a hot reload.
using System.Text.RegularExpressions;

namespace NadeDrill;

public sealed partial class Tally
{
    public const int PairLaps = 2;
    int[]? _pair;   // [the called spot, the thrown one, its first lap, its last]: the latest only

    /// <summary>This rep is one of a wrong call's pair, served as a call (the row's "pair_call").</summary>
    public bool RowPair { get; private set; }

    /// <summary>He threw spot `thrown` on spot `called`'s call: pair them for the next laps (the
    /// same pair again, in its own lap: it goes on, two laps more).</summary>
    public void Pair(int called, int thrown)
    {
        if (called == thrown || Math.Min(called, thrown) < 0 || Math.Max(called, thrown) >= _spots) return;
        var from = _pair is { } p && p[0] == called && p[1] == thrown && PairOn(Lap) ? p[2] : Lap + 1;
        _pair = new[] { called, thrown, from, Lap + PairLaps };
    }

    bool PairOn(int lap) => _pair is { } p && lap >= p[2] && lap <= p[3];

    /// <summary>The next lap's spots with the pair (passed or not) one after the other, the called
    /// one first, where the first of them was.</summary>
    public List<int> Paired(List<int> lap)
    {
        if (!PairOn(Lap + 1) || _pair is not { } p) return lap;
        var at = Math.Max(0, lap.FindIndex(i => i == p[0] || i == p[1]));
        lap.RemoveAll(i => i == p[0] || i == p[1]);
        lap.InsertRange(at, new[] { p[0], p[1] });
        return lap;
    }

    /// <summary>This visit is a lap rep of the pair: served as a call (Promote.cs View).</summary>
    public bool PairCall() => RowPair = Retesting && _lapRetest && PairOn(Lap) && _pair is { } p && (Current == p[0] || Current == p[1]);

    public int[]? KeepPair() => _pair;
    void LoadPair(int[]? p) => _pair = p is { Length: 4 } && p[0] >= 0 && p[1] >= 0 && Math.Max(p[0], p[1]) < _spots ? p : null;
}

public sealed partial class NadeDrill
{
    public const float WrongU = 64f;   // units from another lineup's target: he threw that one
    public const string WrongCallTest = " (wrong call)";   // the self-test's copy (coach.nadewrongcall)
    static readonly Regex FromRx = new(@"\bfrom (.+?)(?: \(|$)", RegexOptions.IgnoreCase);
    string? _wrongLine;   // this throw's result sentence, a wrong lineup's: "WRONG CALL: ..."

    /// <summary>"MID FROM CART": the callout and where it is thrown from (its label's "From Cart").</summary>
    public static string Name(Spot s)
    {
        var call = string.IsNullOrWhiteSpace(s.Callout) ? s.Label.Split(" (")[0] : s.Callout!;
        var from = FromRx.Match(s.Label);
        return (from.Success && !call.Contains(" from ", StringComparison.OrdinalIgnoreCase) && call != s.Label.Split(" (")[0]
            ? $"{call} from {from.Groups[1].Value.Trim()}" : call).ToUpperInvariant();
    }

    /// <summary>The other lineup of the session a burst at `land` is, the nearest, else null.</summary>
    Sibling? Elsewhere(Spot s, float[] land) => _d.Session is not { } ses ? null : ses.Spots.Concat(ses.Spares).Concat(ses.Previews)
        .Where(o => o.Label != s.Label && o.Nade == s.Nade && !o.TargetSuspect && o.Land is { Length: 3 }
                    && Throw.Dist(o.Land, s.Land) > s.Radius + o.Radius && Throw.Dist(land, o.Land) <= Math.Max(o.Radius, WrongU))
        .OrderBy(o => Throw.Dist(land, o.Land)).Select(o => new Sibling { Label = o.Label, Call = Name(o), Land = o.Land }).FirstOrDefault();

    /// <summary>A wrong lineup's result sentence and its pair for the next laps.</summary>
    void WrongCall(Spot s, Sibling w)
    {
        _wrongLine = $"WRONG CALL: that was {w.Call}";
        if (_d.Session is not { } ses || _tally == null) return;
        var thrown = ses.Spots.FindIndex(o => o.Label == w.Label);
        _tally.Pair(_tally.Current, thrown);
        if (w.Ang is { Length: 2 }) _tally.Mixup(_tally.Current, thrown);   // WrongAim.cs: thrown from this spot, so alternately, blind
    }
}
