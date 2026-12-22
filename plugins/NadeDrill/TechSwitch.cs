// NadeDrill: the throw type said as what to do, and the switch practised (review 1797769308: 3 of 4
// misses were the wrong throw type with good aim: T Ramp, a stand-still lineup, jumped twice, up 139
// and 163 u/s, aim 0.8 to 1.2° off; Cart, a jumpthrow, was not jumped, up 0 u/s; the why said "no
// jump" / "jump", which reads as what he did, and he jumped again on the very next Ramp throw).
// Release.Parts says "STAND-STILL lineup: you jumped (up 139 u/s)" and "JUMPTHROW: you didn't jump
// (up 0 u/s)" (TechHint); the why puts it first, and the result's text leads with it as its first
// line, in red, in every view (the call's too: it is no aim help), the rest of the result after it
// (no new line: the why's part moves up). A miss whose only fix is the throw type (no wrong lineup,
// not rushed, no "spot N off", the aim within SwitchDeg of his centred box, LandBox.cs, else of the
// book angle) puts its lineup on the switch: each blind lap (Spare.cs) serves it right after a
// lineup of the other type (Ramp right after Cart, and the other way round), pulling one in (and
// the lineup itself) when the lap has none. Those reps' rows say "tech_switch": true; SwitchClear of
// them landed in a row take it off, a throw-type miss of it puts the count back to 0. Kept across a
// hot reload (Tally.Keep.cs). coach.nadeswitch mirrors it. Self-test: a staged copy of the first
// spot (TechHint.Test) is thrown jumped, TestTechVz up, on its first throw, exact (aim 0).
using System.Drawing;
using CounterStrikeSharp.API;
using DrillCore;

namespace NadeDrill;

public static class TechHint
{
    public const float SwitchDeg = 1.5f;   // the aim within this of his box: the throw type was the only fix
    public const int SwitchClear = 2;      // switch reps landed in a row that take a lineup off the switch
    public const string Test = " (switch)";   // the self-test's staged spot (coach.nadeswitch.SWITCH)
    const string StandWord = "STAND-STILL lineup: you jumped", JumpWord = "JUMPTHROW: you didn't jump";

    public static string Stand(float vz) => $"{StandWord} (up {vz:0} u/s)";
    public static string Jump(float vz) => $"{JumpWord} (up {MathF.Max(0f, vz):0} u/s)";
    public static bool Is(string part) => part.StartsWith(StandWord) || part.StartsWith(JumpWord);
    /// <summary>The why's parts with the throw-type one first (Spot.Why).</summary>
    public static List<string> First(List<string> parts) => parts.Where(Is).Concat(parts.Where(p => !Is(p))).ToList();

    /// <summary>The aim's degrees outside the box of `box` (the book angle's 0 with fewer than LandBox.CentredMin), the bigger axis.</summary>
    public static double Off(IReadOnlyList<double[]>? box, double[] aim)
    {
        double Axis(int k)
        {
            if (box == null || box.Count < LandBox.CentredMin) return Math.Abs(aim[k]);
            double lo = box.Min(a => a[k]), hi = box.Max(a => a[k]);
            return aim[k] > hi ? aim[k] - hi : aim[k] < lo ? lo - aim[k] : 0;
        }
        return Math.Max(Axis(0), Axis(1));
    }

    /// <summary>The lap in serving order: each lineup on the switch right after one of the other type
    /// (`jumps` by spot), one not used as a lead yet if any; both pulled in when missing.</summary>
    public static List<int> Order(List<int> lap, IReadOnlyList<bool> jumps, IEnumerable<int> switching)
    {
        var sw = switching.Where(i => i >= 0 && i < jumps.Count).Distinct().OrderBy(i => i).ToList();
        if (sw.Count == 0) return lap;
        var all = lap.Concat(sw).Distinct().ToList();
        foreach (var x in sw)
            if (!all.Any(i => jumps[i] != jumps[x]) && Enumerable.Range(0, jumps.Count).FirstOrDefault(i => jumps[i] != jumps[x], -1) is var y and >= 0)
                all.Add(y);
        var out_ = all.Where(i => !sw.Contains(i)).ToList();
        var (used, left) = (new HashSet<int>(), new List<int>(sw));
        for (var moved = true; moved && left.Count > 0;)
        {
            moved = false;
            foreach (var x in left.ToList())
            {
                var at = out_.FindIndex(i => jumps[i] != jumps[x] && !used.Contains(i));
                if (at < 0) continue;
                (moved, _) = (true, used.Add(out_[at]));
                out_.Insert(at + 1, x);
                left.Remove(x);
            }
        }
        return out_.Concat(left).ToList();
    }
}

public sealed partial class Tally
{
    Dictionary<int, int> _switch = new();   // a lineup on the switch: its switch reps landed in a row

    public Dictionary<int, int> Switches() => new(_switch);
    void LoadSwitch(Dictionary<int, int>? k) => _switch = (k ?? new()).Where(p => p.Key >= 0 && p.Key < _spots).ToDictionary(p => p.Key, p => p.Value);
    public bool Switching(int spot) => _switch.ContainsKey(spot);
    /// <summary>This throw is a blind-lap rep (Spare.cs's Due.Lap).</summary>
    public bool LapRep => _lapRetest;

    /// <summary>A throw of `spot`: a throw-type-only miss puts it on (back to 0), a landed switch rep counts.</summary>
    public void Switched(int spot, bool techMiss, bool switchRep, bool landed)
    {
        if (techMiss) _switch[spot] = 0;
        else if (switchRep && _switch.TryGetValue(spot, out var n))
        {
            if (!landed) _switch[spot] = 0;
            else if (n + 1 >= TechHint.SwitchClear) _switch.Remove(spot);
            else _switch[spot] = n + 1;
        }
    }
}

public sealed partial class NadeDrill
{
    const float TestTechVz = 250f;   // self-test: the staged spot's jumped throw, this fast up
    float? _testUp;                  // self-test: the jumped throw's speed up at the release
    bool? _lastJumps;                // the type of the lineup thrown last
    readonly HashSet<string> _testJumped = new();

    /// <summary>This throw's throw-type part of the why (null: none): its first part (TechHint.First).</summary>
    string? _tech => _why.Split(", ")[0] is var f && TechHint.Is(f) ? f : null;

    bool _switchRep;                 // this throw is a switch rep: set as it begins (Record ends a retest before its row)

    /// <summary>A throw begins (KeysStart): the big text white again; whether it is a switch rep.</summary>
    void TechStart()
    {
        Tint(Color.White);
        _switchRep = _tally is { Retesting: true, LapRep: true } t && t.Switching(t.Current) && _lastJumps is { } j && Current is { } s && j != s.Jumps;
    }

    static void Tint(Color c)
    {
        if (ScreenText.Entity is not { } t || t.Color.ToArgb() == c.ToArgb()) return;
        t.Color = c;
        Utilities.SetStateChanged(t, "CPointWorldText", "m_Color");
    }

    /// <summary>The release's speed up; the self-test's jumped throw's in place of the bot's.</summary>
    float Up(float vz)
    {
        var v = _testUp ?? vz;
        _testUp = null;
        return v;
    }

    /// <summary>Self-test: the staged spot's first throw is jumped and exact (its own velocity TestTechVz up).</summary>
    float[]? TestJump(Spot s, ref float off)
    {
        if (!s.Label.EndsWith(TechHint.Test)) return s.Vel;
        off = 0f;
        if (!_testJumped.Add(s.Label)) return s.Vel;
        _testUp = TestTechVz;
        return new[] { s.Vel?[0] ?? 0f, s.Vel?[1] ?? 0f, (s.Vel?[2] ?? 0f) + TestTechVz };
    }

    /// <summary>The result's text with the throw-type part as its first line, in red (a miss with one).</summary>
    string TechLead(string text, bool landed)
    {
        if (landed || _tech is not { } t || _wrong != null) return text;
        Tint(Color.Red);
        return t + "\n" + text.Replace(t + ", ", "").Replace(", " + t, "").Replace("\n" + t, "");
    }

    /// <summary>The row's "tech_switch"; the lineup's switch state from this throw (Bias.cs's Aimed).</summary>
    void Switched(Dictionary<string, object?> row, bool landed, Spot s)
    {
        if (_tally == null || row["spot"] is not int n || row["how"] as string == "stuck") return;
        var spot = n - 1;
        var rep = _switchRep && _tally.Switching(spot);   // a promoted one's too ("retest": false)
        row["tech_switch"] = rep;
        var aim = row["dpitch"] is double p && row["dyaw"] is double y ? new[] { p, y } : null;
        var only = !landed && _tech != null && _wrong == null && row["rush"] is not true && !_why.Contains("spot ")
                   && aim != null && TechHint.Off(_centAim.GetValueOrDefault(s.Label), aim) <= TechHint.SwitchDeg;
        _tally.Switched(spot, only, rep, landed);
        _lastJumps = s.Jumps;
    }

    /// <summary>The blind lap in serving order (TechHint.Order).</summary>
    List<int> SwitchLap(Session s, List<int> lap) => TechHint.Order(lap, s.Spots.Select(x => x.Jumps).ToList(), _tally!.Switches().Keys);
}
