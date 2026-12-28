// NadeDrill: the view he is placed at is read back, and set again until it holds (review 1798457114: 22
// of 25 exact-angles throws left 0.9 to 7.7 degrees too low, the same lineup by the same amount each
// time, and the drill said his mouse moved. The cause, a body tilted with the view, is DrillCore View.cs).
// After each place (Held.cs Settle) the row's "placed" gets "ask", the [pitch, yaw] asked for; "queued",
// the view change his client was sent; "next" and "view", his eye on the next tick and Placed.ReadS on (his
// client has answered by then: on all 267 places in the three demos of 2026-12-28 his view was the one sent
// 3 ticks on; 13 ticks on his own mouse had moved it on 7, and setting it again would fight his hand);
// "body", his body's pitch then (0: upright, null: it could not be read); "sets", how often it was set;
// "try", the lineup's try he was placed for. On the exact angles (his own aim is his to move at once) an eye
// over Placed.Deg off in pitch or a body over BodyDeg is set again, up to Sets times, the last the old way
// (Teleport with the pitch: his view for sure, the body tilted). Once it holds, Drift.cs counts his mouse
// from the view read, not from the one asked for.
// A throw from a view that never held is the drill's fault, never his: its projectile goes, a row
// {"event": "view_fault", ...} with no "landed" (as Held.cs: no score, no try, no Drift, LearnVoid or
// Bias), the one sentence Placed.Text, and he is placed again on the same try. At most MaxFaults in a row:
// then the throw counts by where it lands, with nothing said about his mouse, so it never traps him.
// Self-test (coach.nadeplaced): a bot's look is written by its brain each tick, with a slow sway of up to
// 0.6 degrees that no real player has (its rows of 2026-12-28: a sine, body upright, on his own aim too), so
// the test writes the view asked for just before each read. The eye read back is then the test's own; what
// the bot does prove is the body and the queued view change. Once a session it is set to Pitches, then to the
// last the old way (the body must read tilted, or the check sees nothing): the row "view_test". The held
// copy's first exact try looks TestOff away whatever is set: the staged fault.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using DrillCore;

namespace NadeDrill;

public static class Placed
{
    public const float Deg = 0.3f, BodyDeg = 1f, ReadS = 0.1f, TestOff = 10f, TestS = 0.25f;
    public const int Sets = 3, MaxFaults = 2;
    public const string Text = "DRILL FAULT: not your throw, again";
    public static readonly float[] Pitches = { -30f, -45f, -60f, -75f };

    /// <summary>The view or the body is not as asked; a body that could not be read (null) is judged by the view alone.</summary>
    public static bool Bad(float ask, float pitch, float? body) =>
        MathF.Abs(View.Off(pitch, ask)) > Deg || (body is { } b && MathF.Abs(b) > BodyDeg);
}

public sealed partial class NadeDrill
{
    int _viewN, _faults;        // this place; the view faults in a row
    bool _viewBad, _viewTested; // this place's view has not held; the self-test's pitches are done
    float[]? _look;             // self-test: where the bot's look is held
    readonly HashSet<string> _faultTest = new();   // self-test: the staged spots faulted once

    static double[] Deg1(float pitch, float yaw) => new[] { Math.Round(pitch, 2), Math.Round(yaw, 2) };

    /// <summary>After a place (Settle), on the same tick: his eye is still the view asked for.</summary>
    void ViewWatch(CCSPlayerController me, CCSPlayerPawn pawn, Dictionary<string, object?> st)
    {
        var n = ++_viewN;
        _viewBad = false;
        if (Current is not { Pos.Length: 3 } s) return;   // a practice lineup: not placed
        var ask = new[] { pawn.EyeAngles.X, pawn.EyeAngles.Y };
        st["ask"] = Deg1(ask[0], ask[1]);
        st["queued"] = View.Queued(pawn) is { } q ? Deg1(q[0], q[1]) : null;
        (st["sets"], st["try"]) = (1, _tally?.Try);
        if (_d.Test) Look(me, n, ask);
        var tests = _d.Test && !_viewTested;   // ViewTest first (12 ticks), then the read
        if (tests) { _viewTested = true; ViewTest(me, n, ask, 0, new()); }
        Server.NextFrame(() =>
        {
            if (n != _viewN || !me.IsValid || me.PlayerPawn.Value is not { } p) return;
            if (_d.Test && _placed != null && s.Label.EndsWith(Held.Test) && _faultTest.Add(s.Label)) _look = new[] { ask[0] + Placed.TestOff, ask[1] };
            st["next"] = Deg1(p.EyeAngles.X, p.EyeAngles.Y);
        });
        AddTimer(Placed.ReadS + (tests ? Placed.TestS : 0f), () => ViewRead(me, n, ask, st), TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>His view and body Placed.ReadS after they were set: held, set again, or the drill's fault.</summary>
    void ViewRead(CCSPlayerController me, int n, float[] ask, Dictionary<string, object?> st)
    {
        if (n != _viewN || _phase != Phase.Ready || !me.IsValid || me.PlayerPawn.Value is not { } pawn) return;
        if (_look != null) LookAt(me);   // self-test: without the bot's own sway (see the file)
        var (eye, body, sets) = (new[] { pawn.EyeAngles.X, pawn.EyeAngles.Y }, View.Body(pawn), (int)st["sets"]!);
        (st["view"], st["body"]) = (Deg1(eye[0], eye[1]), body is { } b ? Math.Round(b, 1) : null);
        if (_placed == null) { _look = null; return; }   // his own aim
        _viewBad = Placed.Bad(ask[0], eye[0], body);
        _d.Trace($"view: asked {ask[0]:0.0}, {ask[1]:0.0}, reads {eye[0]:0.0}, {eye[1]:0.0}, body pitch {(body is { } c ? $"{c:0.0}" : "not read")}, set {sets}: {(_viewBad ? "off" : "holds")}");
        if (!_viewBad) _placed = eye;   // his mouse's drift from here (Drift.cs)
        if (!_viewBad || sets >= Placed.Sets) { _look = null; return; }
        st["sets"] = ++sets;
        View.Set(pawn, ask[0], ask[1], tilt: sets == Placed.Sets);
        AddTimer(Placed.ReadS, () => ViewRead(me, n, ask, st), TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>At the projectile (Thrown, after HeldThrow): a throw from a view that never held is none of
    /// his (see the file); true when so.</summary>
    bool FaultThrow(Spot s, CBaseCSGrenadeProjectile proj)
    {
        var bad = _viewBad && _placed != null && _tally != null;
        if (!bad || _faults >= Placed.MaxFaults)
        {
            _faults = 0;
            if (bad) _drift = null;   // it goes on by its landing, his mouse not blamed
            return false;
        }
        _faults++;
        _proj = null;
        if (proj.IsValid) proj.Remove();
        _phase = Phase.Pause;
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "view_fault", ["spot"] = _tally!.Current + 1, ["label"] = s.Label, ["view"] = _view,
            ["level"] = _tally.Level, ["try"] = _tally.Try, ["off"] = _drift?.Select(c => Math.Round(c, 1)).ToArray(), ["placed"] = _settled,
        });
        _d.Trace("view fault: his view never held, no throw, placed again");
        _d.Flash(Placed.Text, PauseS);
        Later(PauseS);
        return true;
    }

    /// <summary>Self-test: the bot's look (its brain writes it to its eye each tick) held on `at` until the
    /// view is judged (_look null).</summary>
    void Look(CCSPlayerController me, int n, float[] at)
    {
        _look = at;
        Server.NextFrame(() => LookOn(me, n));
        LookAt(me);
    }

    void LookOn(CCSPlayerController me, int n)
    {
        if (n != _viewN || _look == null || _phase != Phase.Ready || !me.IsValid) return;
        LookAt(me);
        Server.NextFrame(() => LookOn(me, n));
    }

    void LookAt(CCSPlayerController me)
    {
        if (_look is not { } a || me.PlayerPawn.Value is not { } pawn) return;
        if (pawn.Bot is { } bot)
        {
            bot.LookYaw = bot.LookAheadAngle = bot.ForwardAngle = a[1];
            bot.LookPitch = bot.LookUpAngle = a[0];
            bot.LookYawVel = bot.LookPitchVel = 0f;
        }
        (pawn.EyeAngles.X, pawn.EyeAngles.Y) = (a[0], a[1]);
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_angEyeAngles");
    }

    /// <summary>Self-test: the bot set to each of Pitches and, last, the old way; [asked, eye, body, queued] on
    /// the row "view_test", the change on its tick, eye and body two ticks on. Then back to the view asked for.</summary>
    void ViewTest(CCSPlayerController me, int n, float[] ask, int i, List<double?[]> reads)
    {
        if (me.PlayerPawn.Value is not { } pawn) return;
        var old = i == Placed.Pitches.Length;
        var p = Placed.Pitches[old ? i - 1 : i];
        View.Set(pawn, p, ask[1], tilt: old);
        var sent = View.Queued(pawn) is { } q ? Math.Round(q[0], 2) : (double?)null;   // this tick: for a bot it is gone on the next
        _look = new[] { p, ask[1] };
        LookAt(me);
        Server.NextFrame(() => Server.NextFrame(() =>
        {
            if (n != _viewN || !me.IsValid || me.PlayerPawn.Value is not { } w) return;
            reads.Add(new double?[] { p, Math.Round(w.EyeAngles.X, 2), View.Body(w) is { } b ? Math.Round(b, 2) : null, sent });
            if (!old) { ViewTest(me, n, ask, i + 1, reads); return; }
            _d.Row(new Dictionary<string, object?> { ["event"] = "view_test", ["reads"] = reads });
            View.Set(w, ask[0], ask[1]);
            _look = ask;
        }));
    }
}
