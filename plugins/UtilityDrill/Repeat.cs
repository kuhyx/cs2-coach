// His last useful throw, to repeat (review 1797610889: after a useful try 1, try 2 was useful
// 4/18 times, no better than after a wasted one, 5/20: the drill put him back at the match
// start and showed only the match target, so the throw that had just worked was lost). A useful
// throw (F8's not) is the spot's best: where he stood, his eye angles, in the air, crouched, his
// speed (Release with Pos). Tally keeps it per spot (Tally.Saved over a hot reload; a later
// session gets it from coach.utilrepeat, which reads it back from the rows' "release"). Each
// rep at a spot with a best draws a blue ring where he released it and a blue dot 400 u along
// his aim, and its start flash is "REPEAT: blue ring, blue dot, same jump". Rows add "repeat"
// (the rep showed one) and "rel_off" {u, dyaw, dpitch}: his release against it.
using System.Drawing;
using System.Text.Json.Serialization;
using DrillCore;
using Vector3 = System.Numerics.Vector3;

namespace UtilityDrill;

/// <summary>A useful release to repeat, as its row's "release" (coach.utilrepeat writes it to Spot.Best).</summary>
public sealed class Best
{
    public const float DotU = 400f;     // the blue dot: this far along his aim from his eye
    public const float DuckEyeZ = 46f;  // a crouched eye over the origin

    [JsonPropertyName("pos")] public float[] Pos { get; set; } = new float[3];
    [JsonPropertyName("pitch")] public float Pitch { get; set; }
    [JsonPropertyName("yaw")] public float Yaw { get; set; }
    [JsonPropertyName("air")] public bool Air { get; set; }
    [JsonPropertyName("duck")] public bool Duck { get; set; }
    [JsonPropertyName("speed")] public float Speed { get; set; }

    public static Best? Of(Release? r) => r is { Pos: { Length: 3 } p }
        ? new Best { Pos = p.ToArray(), Pitch = r.Pitch, Yaw = r.Yaw, Air = r.Air, Duck = r.Duck, Speed = r.Speed } : null;

    public bool Ok => Pos is { Length: 3 };

    /// <summary>The rep's start flash: "REPEAT: blue ring, blue dot, same jump" (or crouched, same run, still).</summary>
    public string Cue => "REPEAT: blue ring, blue dot, "
        + (Air ? "same jump" : Duck ? "crouched" : Speed > Release.MovingU ? "same run" : "still");

    public Vector3 Eye => new(Pos[0], Pos[1], Pos[2] + (Duck ? DuckEyeZ : Throw.EyeZ));

    /// <summary>DotU along his aim from his eye.</summary>
    public Vector3 Dot
    {
        get
        {
            float p = Pitch * MathF.PI / 180f, y = Yaw * MathF.PI / 180f;
            return Eye + DotU * new Vector3(MathF.Cos(p) * MathF.Cos(y), MathF.Cos(p) * MathF.Sin(y), -MathF.Sin(p));
        }
    }

    /// <summary>The row's "rel_off": his release against this one (units apart, yaw and pitch off, degrees).</summary>
    public Dictionary<string, object>? Off(Release? r)
    {
        if (r is not { Pos: { Length: 3 } p } || !Ok) return null;
        var u = Vector3.Distance(new Vector3(p[0], p[1], p[2]), new Vector3(Pos[0], Pos[1], Pos[2]));
        var dyaw = ((r.Yaw - Yaw) % 360f + 540f) % 360f - 180f;
        return new() { ["u"] = Math.Round(u), ["dyaw"] = Math.Round(dyaw, 1), ["dpitch"] = Math.Round(r.Pitch - Pitch, 1) };
    }
}

public sealed partial class Tally
{
    Best?[] _best;

    static Best?[] Bests(int n, IReadOnlyList<Spot>? of) =>
        Enumerable.Range(0, n).Select(i => of is { } o && i < o.Count && o[i].Best is { Ok: true } b ? b : null).ToArray();

    /// <summary>The current spot's last useful throw (null: none yet).</summary>
    public Best? Repeat => _best[Current];

    /// <summary>A useful throw, not on F8's angles: the current spot's best (EndThrow, before Record).</summary>
    public void Keep(bool useful, bool shown, Release? r)
    {
        if (useful && !shown && Best.Of(r) is { } b) _best[Current] = b;
    }
}

public sealed partial class UtilityDrill
{
    Best? _repeat, _drawn;   // the best this rep shows; the one whose marks are up

    void ClearMarks()
    {
        Marks.Clear();
        _drawn = null;
    }

    /// <summary>The rep starts: the spot's best to repeat, its marks drawn once (F6 again keeps them).</summary>
    void Repeat()
    {
        _repeat = _tally!.Repeat;
        if (_repeat is not { } b || ReferenceEquals(_drawn, b)) return;
        _drawn = b;
        Marks.Ring(new Vector3(b.Pos[0], b.Pos[1], b.Pos[2]), 20f, Color.DodgerBlue, 20, 2f);
        Marks.Text(b.Dot, b.Eye, "\u25CF", Color.DodgerBlue, 10f);
    }
}
