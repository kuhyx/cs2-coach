// NadeDrill: near-perfect misses from before a lineup's first landing count as knife-edge too (review
// 1798457114: Cart From CT Apts missed at 0.47/0.33, 0.07/0.23 and -0.22/0.21° off the book, 270, 212 and
// 212 u off, then landed at -0.01/0.13°; none was tagged, Knife.cs asks for an earlier landing, so the
// next plan served the same coin toss again). KnifeLog takes a lineup's rows of the session in order, the
// live one and a hot reload's by one path. Its first landing, not shown, from an aim within Knife.Deg of the
// mark makes the plain misses before it from as near, feet on the spot, nothing else in their why,
// knife-edge after the fact: "knife_before" on that row (0: none). With the ones that held the ladder
// (Knife.cs) Knife.N tag the lineup fragile. Before the plan swaps it: SafeMin or more centred landings
// within SafeSpread of one of them on both axes, each SafeDeg or more off the mark, no miss within
// SafeSpread of their mean, move the mark there (Proven.cs, the one mover): Banana's two blind tests, 0.6°
// lower and 0.5° left, burst 15 u off while 0.0/0.15° and 0.1/0.2° bounced 155 u away.
// Only throws he aimed himself count, here and for Proven.cs's own rule: on the exact angles (Drift.cs's
// _placed) the drill tilted his body with the view, so his eye, the yellow cross and the nade's start sat
// up to 33 u behind the spot and those throws left up to 7.7° low (idea 1798457114-0). A tilted body could
// outlast the placing, so a mark moves only on landings whose row says his body stood upright: "placed"'s
// "body", idea 0's field, within BodyDeg. A row without it still counts for the fragile tag, never for a
// move: Banana's own rows of that day tag it and move nothing. Without a safer aim, a clean split of
// landings and misses moves it too (KnifeSplit.cs), safe_off as well.
// A moved mark starts a fresh log, its angle proven. "safe_off" ([dpitch, dyaw] off the book, 0.01°) is on
// every row while the mark is the safer one; coach.nadefragile hands it to the next plan (Spot.SafeOff),
// until the lineup is fragile there too. HUD budget: nothing new on screen, his console says why.
// Every row logs "knife_back_ok": today's Cart and Banana rows replayed. coach.nadeknifeback mirrors it.
using System.Text.Json;
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>The safer mark's [dpitch, dyaw] off the book's angles (null: the book's; OwnLoad applies the plan's).</summary>
    [JsonPropertyName("safe_off")] public double[]? SafeOff { get; set; }
}

public sealed partial class KnifeLog
{
    public const int SafeMin = 2;            // centred landings together: a safer aim
    public const double SafeSpread = 0.3;    // within this of the group's first, each axis; no miss as near their mean
    public const double SafeDeg = 0.4;       // each, and their mean, this far off the mark (hypot)

    public const double BodyDeg = 1.0;       // his body's pitch, at most: upright

    readonly List<double[]> _land = new(), _cent = new(), _sure = new(), _miss = new();   // the aims he took himself, off the mark (_sure: centred, upright)
    bool? _own;                  // the rows' frame: his own mark (null: no row yet)
    int _before, _back, _in;     // near misses before the first landing; those it made knife-edge; in-range misses

    /// <summary>The mark's angle landed this session.</summary>
    public bool Known { get; private set; }

    /// <summary>Knife-edge misses that held the ladder.</summary>
    public int Held { get; private set; }

    /// <summary>Fragile by its knife-edge misses.</summary>
    public bool Edge => Held + _back >= Knife.N;

    /// <summary>The row's "fragile": by those, or by Fragile.N misses in his landed range.</summary>
    public bool Tagged => Edge || _in >= Fragile.N;

    internal static bool Is(JsonElement r, string k) => r.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.True;

    static string? Str(JsonElement r, string k) => r.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;

    static double? Num(JsonElement r, string k) => r.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.Number ? v.GetDouble() : null;

    internal static double[]? Two(JsonElement r, string k) =>
        r.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.Array && v.GetArrayLength() == 2 ? v.EnumerateArray().Select(c => c.GetDouble()).ToArray() : null;

    static double[]? Aim(JsonElement r) => Two(r, "aim_01") ?? (Num(r, "dpitch") is { } p && Num(r, "dyaw") is { } y ? new[] { p, y } : null);

    static bool Near(double[] a) => Math.Abs(a[0]) <= Knife.Deg && Math.Abs(a[1]) <= Knife.Deg;

    static bool Within(double[] a, double[] b, double deg) => Math.Abs(a[0] - b[0]) <= deg && Math.Abs(Proven.Wrap(a[1] - b[1])) <= deg;

    /// <summary>He was put on the exact angles: the throw says nothing about the aim.</summary>
    static bool Placed(JsonElement r) => Is(r, "shown") || (r.TryGetProperty("drift", out var d) && d.ValueKind != JsonValueKind.Null);

    /// <summary>The row says his body stood upright (idea 1798457114-0's "placed"): proof for a moved mark.</summary>
    static bool Upright(JsonElement r) =>
        r.TryGetProperty("placed", out var p) && p.ValueKind == JsonValueKind.Object && Num(p, "body") is { } b && Math.Abs(b) <= BodyDeg;

    /// <summary>A near-perfect plain miss: Knife.Is without the earlier landing.</summary>
    static bool Plain(JsonElement r, double[] a) =>
        Str(r, "result") == "missed" && !Is(r, "retest") && !Is(r, "promoted") && !Is(r, "knife_edge") && Near(a)
        && Two(r, "stand_off") is { } o && Math.Sqrt(o[0] * o[0] + o[1] * o[1]) <= Knife.Feet && Str(r, "why") == "";

    void Clear(bool known)
    {
        (_before, _back, Held, Known) = (0, 0, 0, known);
        _land.Clear();
        _cent.Clear();
        _sure.Clear();
        _miss.Clear();
        _up.Clear();
        _off.Clear();
    }

    /// <summary>The mark moved to a proven or a safer aim: a fresh log in its frame, the angle landed.</summary>
    public void Moved()
    {
        Clear(known: true);
        (_own, _in) = (true, 0);
    }

    /// <summary>The lineup's next row; its "knife_before": the misses its landing makes knife-edge.</summary>
    public int Add(JsonElement r)
    {
        var own = Str(r, "aim_ref") == "own";
        if (own != _own || Is(r, "own_pic")) Clear(known: false);
        _own = own;
        if (Is(r, "knife_edge")) Held++;
        var back = Aim(r) is { } a && !Placed(r) && !Is(r, "rush") ? Aimed(r, a) : 0;
        if (Is(r, "proven")) Moved();
        return back;
    }

    int Aimed(JsonElement r, double[] a)
    {
        var res = Str(r, "result");
        if (res == "missed" && Is(r, "aim_in_range") && Fragile.Range(_cent, _land) is { } range && Fragile.In(range, a)) _in++;
        if (res is "missed" or "bounced") _miss.Add(a);
        SplitAdd(r, a, res);   // KnifeSplit.cs
        if (res == "landed") _land.Add(a);
        if (res == "landed" && Str(r, "grade") == "centred")
        {
            _cent.Add(a);
            if (Upright(r)) _sure.Add(a);
        }
        if (Known) return 0;
        if (Plain(r, a)) _before++;
        if (res != "landed" || !Near(a)) return 0;
        (Known, _back) = (true, _before);
        return _back;
    }

    /// <summary>Proven.cs's rule on the centred landings he aimed himself, upright; null: none.</summary>
    public double[]? Far() => Proven.Of(_sure);

    /// <summary>A knife-edge lineup's safer aim, its mean [dpitch, dyaw] off the mark; null: none.</summary>
    public double[]? Safer() =>
        Edge && Proven.Of(_sure.Where(c => Math.Sqrt(c[0] * c[0] + c[1] * c[1]) >= SafeDeg).ToList(), SafeMin, SafeSpread, SafeDeg) is { } m
        && !_miss.Any(x => Within(x, m, SafeSpread)) ? m : null;
}

public static class KnifeBack
{
    // session 1798457104-de_inferno, in order (tests/test_nadeknifeback.py replays the same lines)
    const string Cart = """
        {"result":"missed","shown":true,"drift":[0.1,0.2],"aim_01":[0.06,0.16],"stand_off":[0,0],"why":""}
        {"result":"missed","aim_01":[0.47,0.33],"stand_off":[0,0],"why":""}
        {"result":"missed","aim_01":[0.07,0.23],"stand_off":[0,0],"why":""}
        {"result":"bounced","aim_01":[0.03,-0.27],"stand_off":[0,0],"why":""}
        {"result":"missed","aim_01":[-0.22,0.21],"stand_off":[0,0],"why":""}
        {"result":"landed","grade":"centred","shown":true,"retest":true,"drift":[0,0.1],"aim_01":[0.04,0.12],"stand_off":[0,0]}
        {"result":"landed","grade":"centred","retest":true,"aim_01":[-0.01,0.13],"stand_off":[0,0]}
        {"result":"landed","grade":"centred","retest":true,"aim_01":[0.37,0.09],"stand_off":[0,0]}
        """;
    const string Banana = """
        {"result":"bounced","shown":true,"drift":[2,0.1],"aim_01":[1.98,0.12],"stand_off":[0,0],"why":"aim 2° HIGHER"}
        {"result":"missed","aim_01":[3.23,-8.07],"stand_off":[0,0],"why":"aim 3° HIGHER, 8° more LEFT"}
        {"result":"missed","aim_01":[-0.02,0.15],"stand_off":[0,0],"why":""}
        {"result":"landed","grade":"centred","aim_01":[0.1,0.13],"stand_off":[0,0]}
        {"result":"missed","knife_edge":true,"aim_01":[0.08,0.21],"stand_off":[0,0],"why":""}
        {"result":"landed","grade":"centred","aim_01":[0.1,0.09],"stand_off":[0,0]}
        {"result":"landed","grade":"centred","aim_01":[0.14,0.15],"stand_off":[0,0]}
        {"result":"landed","grade":"centred","aim_01":[0.12,0.11],"stand_off":[0,0]}
        {"result":"landed","grade":"centred","aim_01":[0.57,0.52],"stand_off":[0,0]}
        {"result":"landed","grade":"centred","aim_01":[0.65,0.58],"stand_off":[0,0]}
        """;

    static (int Back, KnifeLog Log) Run(IEnumerable<string> lines)
    {
        var (back, log) = (0, new KnifeLog());
        foreach (var line in lines)
        {
            using var doc = JsonDocument.Parse(line);
            back += log.Add(doc.RootElement);
        }
        return (back, log);
    }

    static bool At(double[]? m, double p, double y) => m != null && Math.Abs(m[0] - p) < 0.001 && Math.Abs(m[1] - y) < 0.001;

    /// <summary>The rule replayed. Cart is fragile, no safer aim; Banana's mark moves with an upright body on its
    /// rows, not as logged (no "body"), not with a tilted one, nor by throws from the exact angles.</summary>
    public static bool RuleOk()
    {
        static Func<string, string> With(string field) => l => l.Replace("\"aim_01\"", field + ",\"aim_01\"");
        var (up, tilted, put) = (With("\"placed\":{\"body\":0}"), With("\"placed\":{\"body\":-29.6}"), With("\"drift\":[0,0]"));
        var (cart, banana) = (Cart.Split('\n').Select(up).ToList(), Banana.Split('\n').Select(up).ToList());
        var (c, b) = (Run(cart), Run(banana));
        var stay = new[] { Banana.Split('\n'), Banana.Split('\n').Select(tilted), banana.SkipLast(1), banana.SkipLast(2).Concat(banana.TakeLast(2).Select(put)) };
        var ok = c is { Back: 3, Log: { Tagged: true, Known: true, Held: 0 } } && c.Log.Safer() == null && c.Log.Far() == null
            && b is { Back: 1, Log: { Tagged: true, Held: 1 } } && At(b.Log.Safer(), 0.61, 0.55) && b.Log.Far() == null
            && stay.Select(Run).All(x => x is { Back: 1, Log.Edge: true } && x.Log.Safer() == null)
            && Run(cart.Select(put)) is { Back: 0, Log: { Tagged: false, Known: false } } && Run(banana.Select(put)).Log.Safer() == null;
        b.Log.Moved();
        return KnifeLog.SplitOk() && ok && b.Log is { Tagged: false, Known: true, Held: 0 } && b.Log.Safer() == null;
    }
}

public sealed partial class NadeDrill
{
    readonly Dictionary<string, KnifeLog> _knifeLog = new();   // a lineup's, this session

    KnifeLog KnifeOf(string label) => _knifeLog.TryGetValue(label, out var l) ? l : _knifeLog[label] = new KnifeLog();

    /// <summary>Proved's, on the finished row: "knife_before", "fragile", "knife_back_ok"; the lineup's log.</summary>
    KnifeLog KnifeBacked(Dictionary<string, object?> row, Spot s)
    {
        var log = KnifeOf(s.Label);
        var was = log.Edge;
        var back = log.Add(JsonSerializer.SerializeToElement(row));
        (row["knife_before"], row["fragile"], row["knife_back_ok"]) = (back, log.Tagged, KnifeBack.RuleOk());
        if (log.Edge && !was)
            _d.Console($"{s.Label}: {log.Held} knife-edge misses and {back} from before its first landing, aim and feet on the book: fragile, the next plan serves another way to its landing");
        return log;
    }

    /// <summary>OwnLoad's, first: the marks the plan already moved to a safer aim (coach.nadefragile).</summary>
    void SafeLoad(IEnumerable<Spot> spots)
    {
        foreach (var s in spots)
            if (s is { Book: null, Ang: { Length: 2 }, SafeOff: { Length: 2 } off }) OwnOff(s, off);
    }

    /// <summary>The lineup's angles become the mark's [dpitch, dyaw] `off` on; them.</summary>
    float[] OwnOff(Spot s, double[] off)
    {
        var own = new[] { (float)(s.Ang![0] + off[0]), (float)Proven.Wrap(s.Ang[1] + off[1]) };
        Own(s, own);
        return own;
    }
}
