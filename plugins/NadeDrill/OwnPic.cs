// NadeDrill: a voided shown throw that lands centred becomes his own picture once he repeats it
// (review 1797771266: on Close Mid Corners his voided learn throw, 60°/68° from the book with his mouse
// moved, landed 9 u off, centred; the drill voided it and repeated it, and his blind throws at that same
// picture, 50° pitch and 37 to 42° yaw, then landed 41.5 and 23.8 u off and passed: the book angle was
// not the only way to hit that ring, and the 3 voids taught him nothing). Builds on LearnVoid.cs without
// undoing it: a shown throw void ONLY for its drift (its click right or unread) that landed centred
// (Edge.cs) keeps his release angles (the angles he was put on + Drift.cs's drift) as the lineup's
// candidate and says "YOUR OWN PICTURE landed 9 u: throw it the same way again" in place of the WRONG
// line; its row logs them as "own_ang". It is still a void (Tally.MaxVoids unchanged). The next throw
// of that lineup, if shown, landed and released within OwnPic.Deg of them on both axes, is his own
// picture: "own_pic": true on its row, no void (the voids end, it goes on as a learn throw), its sentence
// "LANDED: YOUR OWN PICTURE is this lineup's now" in place of the result (not its drift's), and from
// then on in this session the lineup's Ang is his (the book's kept in Book): the exact angles he is put
// on, the drift (Drift.cs), Spot.Why's fix, the yellow cross, the picture and every aim error ("dpitch",
// "dyaw", the session's landed and missed aims shifted to it) go by it, and each row says its frame,
// "aim_ref": "own" or "book". A repeat that misses, or is released elsewhere, is what LearnVoid.cs
// makes it, the candidate gone: a drifted throw that landed by luck has to land a second time.
// A hot reload gets it back from the session's rows (OwnLoad, before SameLoad). The self-test's
// stage-learn copy (its spot "own_test") drifts TestDeg down until it is his (coach.nadeownpic checks it).
using System.Text.Json;
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>The book's [pitch, yaw] once his own picture took Ang's place (null: Ang is the book's).</summary>
    [JsonIgnore] public float[]? Book { get; set; }

    /// <summary>Self-test: the staged learn copy that drifts OwnPic.TestDeg (coach.nadeownpic.STAGE).</summary>
    [JsonPropertyName("own_test")] public bool OwnTest { get; set; }
}

public static class OwnPic
{
    public const float Deg = 3f;           // the repeat's release within this of the candidate, each axis
    public const float TestDeg = 6f;       // self-test: the staged copy's drift down (past NadeDrill.VoidDeg)

    static float Wrap(float d) => (d % 360f + 540f) % 360f - 180f;

    /// <summary>His eye at the release: the angles he was put on plus his drift.</summary>
    public static float[] Release(float[] placed, float[] drift) => new[] { placed[0] + drift[0], Wrap(placed[1] + drift[1]) };

    public static bool Near(float[] a, float[] b) => MathF.Abs(a[0] - b[0]) <= Deg && MathF.Abs(Wrap(a[1] - b[1])) <= Deg;

    public const string Mine = "LANDED: YOUR OWN PICTURE is this lineup's now";   // the repeat's, in place of the result

    public static string Text(float dist) => $"YOUR OWN PICTURE landed {dist:0} u: throw it the same way again";

    /// <summary>An aim [dpitch, dyaw] against `from` turned into one against `to`.</summary>
    public static double[] Shift(double[] aim, float[] from, float[] to) =>
        new[] { aim[0] + from[0] - to[0], Wrap((float)(aim[1] + from[1] - to[1])) };
}

public sealed partial class NadeDrill
{
    float[]? _ownTry;    // a candidate: the release angles of a void that landed centred
    string? _ownFor;     // ... its lineup
    float[]? _ownRow;    // this throw's "own_ang" (null: none)
    bool _ownPic;        // this throw made it his (LearnVoid.ResultText: OwnPic.Mine)

    /// <summary>LearnVoid's, on every throw: true when `ok` (shown, past VoidDeg, no wrong click, landed) and
    /// it is the candidate's repeat, released within Deg (the lineup's Ang is his from now on). The candidate goes.</summary>
    bool OwnRepeat(Spot s, bool ok)
    {
        var cand = _ownFor == s.Label ? _ownTry : null;
        (_ownTry, _ownFor, _ownPic) = (null, null, false);
        if (cand == null || !ok || _placed is not { } p || _drift is not { } d || !OwnPic.Near(OwnPic.Release(p, d), cand)) return false;
        Own(s, cand);
        s.SafeOff = null;   // KnifeBack.cs: his picture takes the safer mark's place
        _aim = Bias.Of(s, p[0] + d[0], p[1] + d[1]);   // this throw's error against his picture
        (_ownPic, _ownRow) = (true, cand);
        _d.Console($"YOUR OWN PICTURE: {cand[0]:0.0}° pitch, {cand[1]:0.0}° yaw is this lineup's from now on");
        return true;
    }

    /// <summary>The lineup's Ang becomes `own` (the book's kept), the session's aims of it shifted to it.</summary>
    void Own(Spot s, float[] own)
    {
        if (s.Ang is not { Length: 2 } a) return;
        s.Book ??= a;
        s.Ang = own;
        foreach (var d in new[] { _landAim, _centAim, _missAim })
            if (d.TryGetValue(s.Label, out var l)) for (var i = 0; i < l.Count; i++) l[i] = OwnPic.Shift(l[i], a, own);
    }

    /// <summary>LearnVoid's, on a void only for its drift that is thrown again: a centred landing keeps his
    /// release as the candidate and gives the HUD's sentence (else null).</summary>
    string? OwnSave(Spot s, bool again, float? dist)
    {
        if (!again || !_centred || dist is not { } u || _placed is not { } p || _drift is not { } d) return null;
        (_ownTry, _ownFor, _ownRow) = (OwnPic.Release(p, d), s.Label, OwnPic.Release(p, d));
        return OwnPic.Text(u);
    }

    /// <summary>Aimed's: the row's "own_ang", "own_pic" and "aim_ref" (see the file).</summary>
    void Owned(Dictionary<string, object?> row, Spot s)
    {
        row["own_ang"] = (_ownRow ?? (s.Book != null ? s.Ang : null))?.Select(c => Math.Round(c, 1)).ToArray();
        (row["own_pic"], row["aim_ref"]) = (_ownPic, s.Book != null ? "own" : "book");
        _ownRow = null;
    }

    /// <summary>Self-test: the bot's drift on a throw from the exact angles (Drift.cs).</summary>
    float TestDrift() => Current is { Book: null, OwnTest: true } ? OwnPic.TestDeg : TestDriftDeg;

    /// <summary>On load, before SameLoad: each lineup this session's rows made his own (a hot reload's).</summary>
    void OwnLoad()
    {
        (_ownTry, _ownFor, _ownRow, _ownPic) = (null, null, null, false);
        var f = Path.Combine(_d.Dir, "results.jsonl");
        if (_d.Session is not { } ses) return;
        SafeLoad(ses.Spots);   // KnifeBack.cs
        if (!File.Exists(f)) return;
        foreach (var line in File.ReadLines(f))
            try
            {
                using var doc = JsonDocument.Parse(line);
                var r = doc.RootElement;
                if (r.ValueKind == JsonValueKind.Object && Proven.Moved(r)   // Proven.cs: or proven
                    && r.TryGetProperty("session", out var id) && id.ValueKind == JsonValueKind.String && id.GetString() == ses.Id
                    && r.TryGetProperty("label", out var lb) && ses.Spots.FirstOrDefault(x => x.Label == lb.GetString()) is { } s
                    && (s.Book == null || KnifeLog.Is(r, "own_pic"))   // his picture, after a safer mark too
                    && r.TryGetProperty("own_ang", out var a) && a.ValueKind == JsonValueKind.Array && a.GetArrayLength() == 2)
                {
                    if ((s.SafeOff = KnifeLog.Two(r, "safe_off")) is { } off) OwnOff(s, off);   // KnifeBack.cs: to 0.01°
                    else Own(s, a.EnumerateArray().Select(c => c.GetSingle()).ToArray());
                }
            }
            catch (Exception e) when (e is JsonException or InvalidOperationException or FormatException) { }
    }

    /// <summary>SameLoad's: a row's aim in its lineup's frame now (a book one of a lineup made his: shifted).</summary>
    double[]? OwnFramed(string label, JsonElement r, double[]? aim) =>
        aim != null && _d.Session?.Spots.FirstOrDefault(x => x.Label == label) is { Book: { } b, Ang: { } a }
        && !(r.TryGetProperty("aim_ref", out var f) && f.ValueKind == JsonValueKind.String && f.GetString() == "own")
            ? OwnPic.Shift(aim, b, a) : aim;
}
