// NadeDrill: after a sideways blind miss he finds the aim again without the mark (review 1798457114:
// after the blind misses on Garden and Moto he landed all 12 throws with the marks, then Moto's next
// test missed the same way by more, 3.6° left, then 5.6° left: the cross showed him the left-right
// landmark, he never had to find it). A lineup's last test or retest (view blind, level test or retest,
// not shown, stuck, rushed, suspect or another lineup's) that missed with its height within HeightDeg
// and SideDeg or more to a side (the row's dpitch and dyaw; dyaw > 0: he aimed LEFT, yaw + is left)
// arms it, and so does any blind miss at a wrong aim he released at before (SameAim.cs); a landed blind throw or another kind of test miss disarms it. The ladder stays as it is.
// Armed, its second 3-second throw (level fade, one landed) is a refind: when the cross fades his view
// turns to TurnBy to that side of the lineup's yaw, his height kept, and the one sentence is Text until
// the release, with no time limit (StuckNow). Never in the middle of a throw: in the air, running or
// just let go, the turn waits (QuietS); thrown before the cross fades, there is none. Let go within
// EarlyS of the turn, still turned: he was already throwing as it came (13 of his 106 throws at this
// step left within 0.4 s of the fade), so the drill spoiled it: no throw of his (as Held.cs), a row
// {"event": "refind_early"} with no "landed", the same try again. Its view is his own aim (no Drift.cs)
// and the turn is no input of his (Stuck.cs). The turn is DrillCore's View.Set: his body stays upright.
// The row: "refind" (he was turned), "refind_due" (armed, this was the throw), both [pitch, yaw] off the
// lineup "refind_sent", the view change queued for his client on the tick of the turn (null: none), and
// "refind_off", his eye ReadS later; "refind_body", his body's pitch then (0: upright). The misses are read
// from results.jsonl, every session's, so a retest's miss counts on the lineup's next ladder and a hot
// reload keeps it. coach.naderefind mirrors it and compares the next test; its two self-test copies (labels
// ending in Test) miss their first throw, the left one's first refind is faked let go too early.
using System.Text.Json;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace NadeDrill;

public static class Refind
{
    public const double HeightDeg = 3.0, SideDeg = 3.0;
    public const float TurnBy = 30f;
    public const float EarlyS = 0.4f, ReadS = 0.1f;
    public const string Text = "Find it again", EarlyText = "The view turned as you let go: again";
    public const string Test = " refind)", TestLeft = " (left refind)";   // coach.naderefind.LEFT, RIGHT

    /// <summary>The side a test's miss arms: 1 he aimed left, -1 right (yaw's sign), 0 another miss.</summary>
    public static int Side(double? dpitch, double? dyaw) =>
        dpitch is { } p && dyaw is { } y && Math.Abs(p) < HeightDeg && Math.Abs(y) >= SideDeg ? Math.Sign(y) : 0;

    /// <summary>One blind throw's word on its lineup's side: null leaves it as it was (a first throw's miss).</summary>
    public static int? Step(string? level, bool landed, double? dpitch, double? dyaw) =>
        landed ? 0 : level is "test" or "retest" ? Side(dpitch, dyaw) : null;
}

public sealed partial class NadeDrill
{
    const float QuietS = 0.1f, QuietSpeed = 30f, LetGoS = 0.5f, TestFadeS = 0.4f;   // TestFadeS: before the bot's throw
    Dictionary<string, int>? _sides;   // label -> the side its last test missed on (null: read the rows again)
    string? _sidesOf;                  // the session they were read for
    int _refindRep = -1;               // the rep his view was turned on
    float _refindAt;                   // when
    double[]? _refindOff, _refindSent;
    double? _refindBody;
    bool _refindDue, _refindFaked;     // due: read as the throw starts (Record has moved the streak on by the row)

    /// <summary>He was turned on this throw and it is still his own aim (not F8's exact angles).</summary>
    bool RefindOn => _refindRep == _rep && _view == "fade";
    bool Refinding => RefindOn && _phase == Phase.Ready;

    /// <summary>The HUD's one sentence once he was turned (null: none).</summary>
    string? RefindHud() => Refinding ? Refind.Text : null;

    /// <summary>This throw is the armed lineup's second 3-second one: the side, else 0.</summary>
    int RefindSide(Spot s) => _view == "fade" && _tally is { Streak: 1 } && s is { Pos.Length: 3, Ang.Length: 2 }
        ? Sides().GetValueOrDefault(s.Label) : 0;

    Dictionary<string, int> Sides()
    {
        if (_d.Session is not { } s) return new();
        if (_sides != null && _sidesOf == s.Id) return _sides;
        (_sides, _sidesOf) = (new(), s.Id);
        _blindMiss.Clear();   // SameAim.cs
        var res = Path.Combine(_d.Dir, "results.jsonl");
        if (s.Test) SideRows(s.TaughtFrom, s.Map, null);
        SideRows(res, s.Map, s.Test ? s.Id : null);
        return _sides;
    }

    void SideRows(string? f, string map, string? id)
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
                        || id != null && Str(r, "session") != id || Str(r, "view") != "blind" || Is(r, "shown") || Is(r, "rush")
                        || Is(r, "suspect") || Str(r, "wrong_lineup") != null || Str(r, "how") == "stuck" || !r.TryGetProperty("landed", out _)) continue;
                    var aim = OwnFramed(l, r, Num(r, "dpitch") is { } p && Num(r, "dyaw") is { } y ? new[] { p, y } : null);   // OwnPic.cs
                    if (BlindStep(l, Str(r, "level"), Is(r, "landed"), aim, out _) is { } side) _sides![l] = side;
                }
                catch (JsonException) { }
            }
        }
        catch (IOException) { }
    }

    /// <summary>The cross has faded (StartRep's timer): his view turned, once he is not in the middle of a throw.</summary>
    void RefindTurn(Spot s)
    {
        var side = RefindSide(s);
        if (side == 0 || _d.Me() is not { } me || me.PlayerPawn.Value is not { } pawn) return;
        var rep = _rep;
        if (!_d.Test && MidThrow(pawn))
        {
            AddTimer(QuietS, () => { if (rep == _rep && _phase == Phase.Ready) RefindTurn(s); }, TimerFlags.STOP_ON_MAPCHANGE);
            return;
        }
        var (pitch, yaw) = (pawn.EyeAngles.X, View.Off(s.Ang![1] + side * Refind.TurnBy, 0));
        View.Set(pawn, pitch, yaw);
        (_refindSent, _refindBody) = (View.Queued(pawn) is { } q ? Off(s, q[0], q[1]) : null, null);
        (_refindRep, _refindAt, _pitch, _yaw) = (rep, Server.CurrentTime, pitch, yaw);   // not his input (Stuck.cs)
        _refindOff = Off(s, pitch, yaw);
        if (_d.Test) Look(me, _viewN, new[] { pitch, yaw });   // Placed.cs: without the bot's own sway, until the read
        AddTimer(Refind.ReadS, () => RefindRead(s, rep), TimerFlags.STOP_ON_MAPCHANGE);
        _d.Console($"{s.Label}: your blind aim was wrong, so the view turned {Refind.TurnBy:0}° {(side > 0 ? "left" : "right")}: find the picture, no time limit");
        _d.Trace($"refind: turned to {_refindOff[0]:0.0} pitch, {_refindOff[1]:0.0} yaw off the lineup, sent {(_refindSent is { } c ? $"{c[0]:0.0}, {c[1]:0.0}" : "nothing")}");
    }

    /// <summary>ReadS after the turn: his eye and body. In the self-test the eye is held by the test (Placed.cs Look):
    /// what the bot proves is the queued change and the body.</summary>
    void RefindRead(Spot s, int rep)
    {
        if (rep != _rep) return;   // placed again: the look is that place's
        _look = null;
        if (!Refinding || _d.Me()?.PlayerPawn.Value is not { } p) return;
        _refindOff = Off(s, p.EyeAngles.X, p.EyeAngles.Y);
        _refindBody = View.Body(p) is { } b ? Math.Round(b, 1) : null;
    }

    static double[] Off(Spot s, float pitch, float yaw) => Drift.Of(s.Ang!, pitch, yaw).Select(c => Math.Round(c, 1)).ToArray();

    bool MidThrow(CCSPlayerPawn p) => !((PlayerFlags)p.Flags).HasFlag(PlayerFlags.FL_ONGROUND)
        || p.AbsVelocity is { } v && MathF.Sqrt(v.X * v.X + v.Y * v.Y) > QuietSpeed
        || _letGo is { } g && Server.CurrentTime - g < LetGoS;

    /// <summary>At the projectile (Thrown): let go within EarlyS of the turn, his view still turned: no throw
    /// of his, the same try again (see the file); true when so. The self-test's bot aims as it throws: faked once.</summary>
    bool RefindEarly(Spot s, CBaseCSGrenadeProjectile proj)
    {
        if (!RefindOn || _tally == null || _d.Me()?.PlayerPawn.Value is not { } pawn) return false;
        var after = Server.CurrentTime - _refindAt;
        var off = Drift.Of(s.Ang!, pawn.EyeAngles.X, pawn.EyeAngles.Y)[1];
        if (_d.Test && !_refindFaked && s.Label.EndsWith(Refind.TestLeft)) (_refindFaked, off) = (true, Refind.TurnBy);
        if (after >= Refind.EarlyS || MathF.Abs(off) < Refind.TurnBy / 2) return false;
        _proj = null;
        if (proj.IsValid) proj.Remove();
        _phase = Phase.Pause;
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "refind_early", ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["view"] = _view,
            ["level"] = _tally.Level, ["try"] = _tally.Try, ["after_s"] = Math.Round(after, 2),
        });
        _d.Trace($"refind: let go {after:0.00} s after the turn: no throw of his, again");
        _d.Flash(Refind.EarlyText, PauseS);
        Later(PauseS);
        return true;
    }

    /// <summary>Self-test: a copy's first blind throw goes off, its ladder follows.</summary>
    bool TestRefindMiss(Spot s) => s.Label.EndsWith(Refind.Test) && _tally is { Try: 0, Retesting: false };

    /// <summary>Aimed's: the row's fields; a blind throw then arms or disarms its lineup.</summary>
    void Refound(Dictionary<string, object?> row, Spot s)
    {
        var sides = Sides();
        var turned = RefindOn;
        (_sameAim, row["same_aim"]) = (null, false);
        row["refind"] = turned;
        row["refind_due"] = _refindDue && row["view"] as string == "fade";
        (row["refind_sent"], row["refind_off"]) = turned ? (_refindSent, _refindOff) : (null, null);
        row["refind_body"] = turned ? _refindBody : null;
        if (row["view"] as string != "blind" || row["shown"] is true || row["rush"] is true || row["suspect"] is true
            || row["wrong_lineup"] != null || row["how"] as string == "stuck") return;
        var aim = row["dpitch"] is double p && row["dyaw"] is double y ? new[] { p, y } : null;
        if (BlindStep(s.Label, row["level"] as string, row["landed"] is true, aim, out var same) is { } side) sides[s.Label] = side;
        if (same) (_sameAim, row["same_aim"]) = (SameAim.Text(aim!), true);
    }

    /// <summary>Fade's marks this long (Help.cs Fades); the self-test's refind turns before the bot throws.</summary>
    float RefindFade()
    {
        _refindDue = Current is { } s && RefindSide(s) != 0;
        return _refindDue && _d.Test ? TestFadeS : FadeS;
    }
}
