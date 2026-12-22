// StrafeFlow: the side to start the next session on, named on the end screen (review 1797772732: tap %
// was 0 on both sides, so the 10-point rule picked no weak side, yet both let-gos were A runs, 2 of 19
// against 0 of 21 on D, and nothing said so). Each synced stop counts toward its run side (Saved.SideN,
// its taps on the 0.15 s standard, its let-gos, its self stops' gap_ms). NextLead() is
// coach.strafeflowside.lead(): with SideMin synced stops on each side, the side whose tap % is LeadGap
// points or more under the other's; else the higher let-go %; else the longer median gap (an int, the
// middle two's mean truncated, as the coach's). The coach leads the next session with it (10 stops on taps, 5 on a tie-break).
// One sentence: no new line while he plays; the end screen's first line ends with it, "Session over ·
// A runs: 2 let-gos, D runs: 0, start on A". Each self stop row and the end row say "lead_next" (the
// side so far, null: none) and "lead_said" (those words).
namespace StrafeFlow;

public sealed partial class Saved
{
    public int[] SideN { get; set; } = new int[2];       // synced stops per run side: A, D
    public int[] SideTaps { get; set; } = new int[2];    // of them clean on the 0.15 s standard
    public int[] SideLetGos { get; set; } = new int[2];  // of them let-gos
    public List<int> GapsA { get; set; } = new();        // A runs' self gap_ms
    public List<int> GapsD { get; set; } = new();        // D runs' self gap_ms
}

public sealed partial class StrafeFlow
{
    const int SideMin = 8;       // synced stops a side needs to be compared (coach SIDE_MIN)
    const double LeadGap = 10;   // tap % points between the sides (coach LEAD_GAP)
    const int StandardMs = 150;  // a "slow" stop this soon after his counter press is a tap (coach STANDARD_MS)
    const int UnreadMs = 300;    // his keys unread: that more, from STOP (coach REACT_MS)

    /// <summary>A synced stop counted toward its run side, then the side so far on a self row.</summary>
    void SideRow(Dictionary<string, object?> row, bool sync)
    {
        if (sync)
        {
            var k = row["dir"] is "D" ? 1 : 0;
            _n.SideN[k]++;
            if (Tapped(row)) _n.SideTaps[k]++;
            if (row["result"] is "let_go") _n.SideLetGos[k]++;
            if (row.GetValueOrDefault("pace") is "self" && row["gap_ms"] is int g) (k == 0 ? _n.GapsA : _n.GapsD).Add(g);
        }
        if (row.GetValueOrDefault("pace") is "self") LeadNext(row);
    }

    /// <summary>Clean on the 0.15 s standard (coach.strafeflow.standard).</summary>
    static bool Tapped(Dictionary<string, object?> row)
    {
        if (row["clean"] is true) return true;
        var keyed = row.GetValueOrDefault("keys") as bool?;
        var ms = (keyed == true ? row.GetValueOrDefault("decel_ms") : row["stop_ms"]) as int?;
        return row["result"] is "slow" && ms is { } m && m <= StandardMs + (keyed == false ? UnreadMs : 0);
    }

    /// <summary>The side to start the next session on and the words that name it; null: none.</summary>
    (string Side, string Said)? NextLead()
    {
        if (_n.SideN.Any(x => x < SideMin)) return null;
        double Pct(int[] k, int i) => Math.Round(100.0 * k[i] / _n.SideN[i], 1);
        static int? Gap(List<int> g)
        {
            var o = g.Order().ToList();
            return o.Count == 0 ? null : o.Count % 2 == 1 ? o[o.Count / 2] : (o[o.Count / 2 - 1] + o[o.Count / 2]) / 2;
        }
        var (ta, td, la, ld) = (Pct(_n.SideTaps, 0), Pct(_n.SideTaps, 1), Pct(_n.SideLetGos, 0), Pct(_n.SideLetGos, 1));
        var (ga, gd) = (Gap(_n.GapsA), Gap(_n.GapsD));
        int k;
        string why;
        if (Math.Abs(td - ta) >= LeadGap) (k, why) = (td > ta ? 0 : 1, "tap");
        else if (la != ld) (k, why) = (la > ld ? 0 : 1, "let_go");
        else if (ga is { } a && gd is { } d && a != d) (k, why) = (a > d ? 0 : 1, "gap");
        else return null;
        var (w, o) = (k == 0 ? "A" : "D", k == 0 ? "D" : "A");
        var said = why switch
        {
            "tap" => $"{w} runs: {_n.SideTaps[k]} of {_n.SideN[k]} tapped, {o} runs: {_n.SideTaps[1 - k]} of {_n.SideN[1 - k]}",
            "let_go" => $"{w} runs: {_n.SideLetGos[k]} let-go{(_n.SideLetGos[k] == 1 ? "" : "s")}, {o} runs: {_n.SideLetGos[1 - k]}",
            _ => $"{w} runs: gap {(k == 0 ? ga : gd)} ms, {o} runs: {(k == 0 ? gd : ga)} ms",
        };
        return (w, $"{said}, start on {w}");
    }

    /// <summary>A row's side so far: "lead_next" and "lead_said" (null: none).</summary>
    Dictionary<string, object?> LeadNext(Dictionary<string, object?> row)
    {
        var next = NextLead();
        row["lead_next"] = next?.Side;
        row["lead_said"] = next?.Said;
        return row;
    }

    /// <summary>The end screen's words after "Session over" at his own pace ("" without a side).</summary>
    string NextSaid() => _d.Session is { } s && Self(s) && NextLead() is { } n ? $" · {n.Said}" : "";
}
