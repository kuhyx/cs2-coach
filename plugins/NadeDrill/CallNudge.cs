// NadeDrill: the same edge twice on a call gets a 1 s aim nudge (review 1797770120: Top Mid's 4 of 4
// call reps landed 90.8-92.4 u off, each "aim 5.5° more RIGHT", while his blind reps on the spot were
// 7-10 u: a wrong call picture, served 4 times; idea 1797769308-4's weak lap missed it, Top Mid had 4
// centred landings). A lineup's call reps (rows with "landed", view "call", not shown) since its last
// call rep that was no edge landing (centred, a miss, stuck) or a nudge: when the last two are edge
// landings ("grade", Edge.cs) whose aims [dpitch, dyaw] are within NearDeg of each other and their mean
// names a fix (past Edge.Min), its next call rep is a nudge: once his feet are within ReachU of the
// spot the yellow aim cross shows for NudgeS (Help.cs) and the one sentence, until the release, is
// "Your call picture is 5.5° LEFT of the book" (the mean's bigger axis). The rep after it is a plain
// call again. The row: "call_nudge" (that sentence, null: none), "nudged" (he reached the spot, the
// cross shown). A self-test reads its staged rows first (taught.jsonl, any session): the bot is put
// on the spot TestReachS into the rep and throws exact (Marks.cs). coach.nadenudge mirrors it.
using System.Drawing;
using System.Globalization;
using System.Text.Json;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Modules.Timers;
using DrillCore;

namespace NadeDrill;

public static class CallNudge
{
    public const double NearDeg = 1.0;   // the two edge aims this close: the same picture
    public const float ReachU = 32f, TestReachS = 0.3f;
    public const string Test = " (call nudge)";   // coach.nadenudge.TEST: the staged copy

    /// <summary>One call rep into its lineup's run: an edge landing with an aim joins it, anything else (or a nudge) clears it.</summary>
    public static void Step(List<double[]> run, bool landed, string? grade, double[]? aim, bool nudge)
    {
        if (nudge || !landed || grade != "edge" || aim == null) run.Clear();
        else run.Add(aim);
    }

    /// <summary>"Your call picture is 5.5° LEFT of the book" from the run's last two aims; null: no nudge.</summary>
    public static string? Line(IReadOnlyList<double[]> run)
    {
        if (run.Count < 2) return null;
        var (a, b) = (run[^2], run[^1]);
        if (Math.Sqrt((a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1])) > NearDeg + 1e-9) return null;
        var (p, y) = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
        var (k, v) = Math.Abs(y) > Math.Abs(p) ? (1, y) : (0, p);
        if (Math.Abs(v) <= Edge.Min) return null;
        var side = k == 1 ? (v > 0 ? "LEFT of" : "RIGHT of") : (v > 0 ? "BELOW" : "ABOVE");   // + aim more right / higher
        return $"Your call picture is {Math.Abs(v).ToString("0.0", CultureInfo.InvariantCulture)}° {side} the book";
    }
}

public sealed partial class NadeDrill
{
    Dictionary<string, List<double[]>>? _calls;   // label -> its call run (null: read the rows again)
    string? _nudge;   // this call rep's sentence (null: a plain rep)
    bool _nudged;     // he reached the spot: the cross shown

    Dictionary<string, List<double[]>> Calls()
    {
        if (_calls != null || _d.Session is not { } s) return _calls ?? new();
        _calls = new();
        if (s.Test) CallRows(s.TaughtFrom, s.Map, null);
        CallRows(Path.Combine(_d.Dir, "results.jsonl"), s.Map, s.Id);
        return _calls;
    }

    void CallRows(string? f, string map, string? id)
    {
        if (f == null) return;
        try
        {
            foreach (var ln in File.ReadLines(f))
            {
                try
                {
                    using var doc = JsonDocument.Parse(ln);
                    var r = doc.RootElement;
                    if (r.ValueKind != JsonValueKind.Object || Str(r, "label") is not { } l || (Str(r, "map") ?? map) != map
                        || id != null && Str(r, "session") != id || Str(r, "view") != "call" || Is(r, "shown")
                        || !r.TryGetProperty("landed", out _)) continue;
                    if (!_calls!.TryGetValue(l, out var run)) _calls[l] = run = new();
                    CallNudge.Step(run, Is(r, "landed"), Str(r, "grade"), Num(r, "dpitch") is { } p && Num(r, "dyaw") is { } y ? new[] { p, y } : null,
                                   Str(r, "call_nudge") != null);
                }
                catch (JsonException) { }
            }
        }
        catch (IOException) { }
    }

    /// <summary>StartRep: a call rep after the same edge twice is a nudge (the self-test's bot then walks there at once).</summary>
    void NudgeArm(Spot s, int rep)
    {
        (_nudge, _nudged) = (null, false);
        if (_view != "call" || s.Pos is not { Length: 3 } || (_nudge = CallNudge.Line(Calls().GetValueOrDefault(s.Label) ?? new())) == null) return;
        _d.Console($"{s.Label}: your last 2 calls landed on the edge with the same aim; at the spot the aim cross shows for {NudgeS:0} s");
        if (_d.Test && _d.Me() is { } me)
            AddTimer(CallNudge.TestReachS, () => { if (rep == _rep && _phase == Phase.Ready && me.IsValid) Game.Place(me, s.Start(false)); },
                     TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>Each tick he may throw (PillarNear): his feet reach the spot on a nudge rep, the cross for NudgeS.</summary>
    void NudgeNear()
    {
        if (_nudge == null || _nudged || _view != "call" || Current is not { Pos: { Length: 3 } at } s
            || _d.Me()?.PlayerPawn.Value?.AbsOrigin is not { } o || MathF.Sqrt((o.X - at[0]) * (o.X - at[0]) + (o.Y - at[1]) * (o.Y - at[1])) > CallNudge.ReachU) return;
        _nudged = true;
        AimCross(s, Color.Yellow, AimReach(s));   // Ground.cs, AimWall.cs
        _d.Console(_nudge);
        var rep = _rep;
        AddTimer(NudgeS, () => { if (rep == _rep && _phase == Phase.Ready) DrawMarks(s); }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>The HUD's one sentence once he reached the spot on a nudge rep (null: none).</summary>
    string? NudgeHud() => _nudged && _phase == Phase.Ready ? _nudge : null;

    /// <summary>The row's "call_nudge" and "nudged"; a call row joins its lineup's run.</summary>
    Dictionary<string, object?> Nudged(Dictionary<string, object?> row)
    {
        (row["call_nudge"], row["nudged"]) = (_nudge, _nudged);
        if (row["view"] as string == "call" && row["shown"] is false && row["label"] is string l)
        {
            var calls = Calls();
            if (!calls.TryGetValue(l, out var run)) calls[l] = run = new();
            CallNudge.Step(run, row["landed"] is true, row["grade"] as string,
                           row["dpitch"] is double p && row["dyaw"] is double y ? new[] { p, y } : null, _nudge != null);
        }
        return row;
    }
}
