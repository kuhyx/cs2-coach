// NadeDrill: good lineups (cs2util's, drills/lineups/) learned as on a nade training map,
// then thrown from memory, then on a call alone, on a local server.
//
// The coach writes csgo/nadedrill/session.json (coach.nadedrill, coach.nadeplan: map, spots,
// tries, laps). Each spot has a stage. learn: you stand on the spot on the exact angles, with
// the stand pillar (blue), run line (orange), the aim circle (yellow, a red dot) and the
// landing ring (green) drawn (NadeDrill.Marks.cs). aim: on the spot, turned away, the aim
// yours (circle hidden). A throw is followed by the smoke camera (NadeDrill.Cam.cs).
// call: at your side's spawn with only the call ("Smoke: Window"); walk there, throw it.
// The plugin reads where his own throw bursts (its detonate event, a molotov its fire: NadeDrill.Own.cs)
// and how far that is from the lineup's burst; a miss says why (off the ring, the aim off by
// so many degrees, no jump, the release off the jump, the button: Release.cs; from the exact angles,
// how far his mouse moved: Drift.cs; a target_suspect spot does not count; one back off the wall in front: Bounce.cs). The first throw at a spot counts (a retest later: Retest.cs). Stuck is seen, not asked for:
// a miss, or no throw in Session.Stuck (45 s from spawn, 30 s on the spot: a "stuck" row, a
// missed throw), sends the spot to the marks (Tally.Level: blind -> hints -> fade -> test ->
// passed; Tally.MissesToSkip misses in a row at one level move it on); stalled with the marks shown, it puts you back on the exact angles.
// No input for 3 s or the scoreboard pauses the throw (its clocks; a long pause starts it again; Idle.cs).
// A counted miss shows the lineup's picture (Picture.cs).
// F8 (css_nade_show) shows the angles at once (that throw does not count). F6
// (css_nade_again) re-places you, F7 (css_nade_next) skips.
//
// The throw is the projectile appearing (OnEntitySpawned), not weapon_fire: a grenade's
// weapon_fire may come at the pin pull. Self-test: no bot can aim a lineup, so the plugin
// spawns the projectile for the bot (CS:GO's throw formula, Model.cs Throw). The first
// throw of every other spot goes 20 degrees off, the retry is exact: one lands, one misses.
// A projectile that never bursts (a smoke spawned by name may not) is read where it rests.
//
// One JSON line per throw in csgo/nadedrill/results.jsonl; coach.nadedrill scores it.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using System.Drawing;
using Vector3 = System.Numerics.Vector3;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill : BasePlugin
{
    public override string ModuleName => "NadeDrill";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Your match lineups from memory: where each nade bursts";

    const float FlyMaxS = 15f;      // no burst by then: read where it is
    const float GoneS = 0.5f;       // the projectile went with no burst event this long after
    const float TestThrowS = 0.7f;   // self-test: the plugin throws this long after the bot is placed
    const float TestOffDeg = 20f;

    enum Phase { Idle, Ready, Flying, Pause, Done }

    Drill<Session> _d = null!;
    Tally? _tally;
    Phase _phase = Phase.Idle;
    float _repStart, _thrownAt, _restFor, _lastTick;
    float? _goneAt;
    double? _releaseT;   // unix time of the release (the review's crosshair frame); none when stuck
    float[]? _lastPos, _trail;
    CBaseCSGrenadeProjectile? _proj;
    bool _shown, _pendingStart;
    string _view = "blind", _why = "";   // this throw's view (Tally.View); what went wrong at the release
    const float FadeS = 3f;    // fade: the run line and the aim mark this long
    bool _faded;
    int _rep;

    public override void Unload(bool hotReload)
    {
        _d?.Unloaded();  // its state for the new build: Keep.cs
        CamOff();
        Marks.Clear();   // a reload: Marks.cs
        ScreenText.Clear();
    }

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[] { "bot_kick", "bot_quota 0", "bot_quota_mode normal", "bot_chatter off", "bot_stop 1",
                                    "sv_infinite_ammo 0", "ammo_grenade_limit_total 5" },
            TestBots = new[] { "bot_add_ct" },
            NoSession = "NadeDrill: no lineup session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                DropMoving(); BiasLoad();   // Moving.cs, Bias.cs
                View.BotAsClient = _d.Test;
                if (_d.Session is { } ses && (ses.Test ? ses.TaughtFrom : Path.Combine(_d.Dir, "results.jsonl")) is { } rows
                    && Taught.Check(ses, rows) is > 0 and var n)
                    _d.Trace($"{n} lineups he never landed: learn first");
                _tally = _d.Session is { } s ? new Tally(s.Spots.Count, s.Tries) : null;
                if (_tally != null && _d.Kept<Tally.Saved>() is { } k) _tally.Load(k); else Resume();   // a crash: Resume.cs
                Regone();  // Gone.cs
                SyncSpares(); SyncUp();
                _phase = Phase.Idle;
                _proj = null;
            },
            State = () => _tally?.Save(), SkipSpot = SkipAt, OnSkip = DropSpot,
            Begin = StartRep,
            HudBody = HudBody,
            BigHud = true, OneSentence = true,   // NadeDrill.Big.cs
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterListener<Listeners.OnEntitySpawned>(OnSpawned);
        // A deleted projectile's memory is gone: drop it here, never ask it IsValid later.
        RegisterListener<Listeners.OnEntityDeleted>(ent =>
        {
            if (_proj != null && ent.Handle == _proj.Handle)
            {
                _proj = null;
                _goneAt ??= Server.CurrentTime;
            }
        });
        OwnBursts(); MarkCommand();   // NadeDrill.Own.cs, Landmark.cs
        AddCommand("css_nade_again", "NadeDrill: this spot again", (p, _) => Restart(skip: false));
        AddCommand("css_nade_next", "NadeDrill: next spot", (p, _) => Restart(skip: true));
        AddCommand("css_nade_show", "NadeDrill: the exact angles (this throw does not count)", (p, _) => ShowAngles());
        _d.Load(hotReload);
    }

    Spot? Current => _d.Session is { Spots.Count: > 0 } s && _tally != null ? s.Spots[_tally.Current] : null;

    // ---- a throw

    void StartRep()
    {
        _pendingStart = false;
        CamOff();
        if (_phase == Phase.Done || NoTimeFor() || RetestWait() || Current is not { } s || _d.Session is not { } session) return;
        var me = _d.Me();
        _d.Trace($"start throw: spot {_tally!.Current + 1} try {_tally.Try + 1}, me {me?.PlayerName}/{me?.Team}");
        if (me == null) return;
        if (me.Team != CsTeam.CounterTerrorist) me.ChangeTeam(CsTeam.CounterTerrorist);
        if (!me.PawnIsAlive)
        {
            me.Respawn();
            Later(0.3f);
            return;
        }
        // blind: on the spot, the landing ring only (a call: from his side's spawn); hints: the
        // marks, his own aim; fade: the run and the aim gone after FadeS; learn (show_angles): exact.
        _view = session.ShowAngles ? "learn" : _tally.View(s);
        _faded = false;
        var rep = ++_rep;
        if (Fades is { } fs) AddTimer(fs, () => { if (rep == _rep && _phase == Phase.Ready && !_faded) { _faded = true; DrawMarks(s); RefindTurn(s); } },
                                      TimerFlags.STOP_ON_MAPCHANGE);
        _shown = _view == "learn";
        (_why, _aim) = ("", null);
        KeysStart();   // Release.cs
        ClearForThrow();
        var start = Away(s, s.Start(_shown));   // StartOff.cs
        Game.Equip(me, start);
        if (_view == "call" && Spawn(s) is { } sp) Game.Place(me, sp);
        else Game.Place(me, start);   // no pos (a practice lineup): he walks there
        Settle(me, rep: true);   // Held.cs
        (_placed, _drift) = (_shown && start.Pos != null ? start.Ang : null, null);   // Drift.cs
        NudgeArm(s, rep); DrawMarks(s);   // CallNudge.cs
        _repStart = _lastTick = Server.CurrentTime;
        StuckStart(_repStart);
        _proj = null;
        _lastPos = _trail = null;
        _flight.Clear(); CamProbes();
        _goneAt = null;
        _restFor = 0;
        _d.Started ??= DrillKit.Now();
        _phase = Phase.Ready;
        StartFlash(s);   // NadeDrill.Big.cs
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Weapon}"); });
        if (_d.Test) TestStart(Capped(s));   // Rush.cs, TestSpeed.cs
    }

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartRep, TimerFlags.STOP_ON_MAPCHANGE);
    }

    void OnTick()
    {
        Hold(); CamHold();   // the picture, the landing view: Picture.cs, NadeDrill.CamHold.cs
        if (_phase is Phase.Ready && _d.TimeUp())
        {
            Finish("timeup");
            return;
        }
        if (_phase is Phase.Ready) Keys(Server.CurrentTime);   // Release.cs
        if (_phase is Phase.Ready && StuckNow()) return;
        if (_phase is Phase.Ready) PillarNear();
        if (_phase != Phase.Flying || Current is not { } s) return;
        var now = Server.CurrentTime;
        var dt = now - _lastTick;
        _lastTick = now;
        if (_proj is { } p && p.AbsOrigin is { } o)
        {
            // the flight drawn behind it (kuhy: "a smoke camera that shows as it is being thrown and where it lands")
            if (_trail is not { } t || Throw.Dist(t, new[] { o.X, o.Y, o.Z }) >= 12f)
            {
                if (_trail is { } u) FlightLine(new Vector3(u[0], u[1], u[2]), new Vector3(o.X, o.Y, o.Z));
                _trail = new[] { o.X, o.Y, o.Z };
            }
            _lastPos = new[] { o.X, o.Y, o.Z };
            BounceTick(p.Bounces, _lastPos);   // Bounce.cs
            var v = p.AbsVelocity;
            CamFollow(new Vector3(o.X, o.Y, o.Z), new Vector3(v.X, v.Y, v.Z));
            _restFor = v.X * v.X + v.Y * v.Y + v.Z * v.Z < 25f ? _restFor + dt : 0f;
            if (s.Nade == "smokegrenade" && _restFor >= RestS)
            {
                _d.Trace("the smoke rests with no burst: read where it lies");
                p.Remove();
                EndThrow(_lastPos, "rest");
                return;
            }
        }
        if (_goneAt is { } g && now - g >= GoneS) EndThrow(_lastPos, "gone");
        else if (now - _thrownAt > FlyS) EndThrow(_lastPos, "timeout");   // TestSpeed.cs
    }

    void EndThrow(float[]? land, string how)
    {
        if (_d.Session is not { } session || _tally == null || Current is not { } s) return;
        float? dist = land != null ? Throw.Dist(land, s.Land) : null;
        var landed = Lift(s, Landed(dist, s, land), dist);   // Edge.cs, SuspectLift.cs
        var (retest, up) = _tally.Rep();   // Promote.cs
        var first = _tally.Try == 0 && !retest;
        var (spot, level) = (_tally.Current + 1, _tally.Level);   // before Record moves on: this throw's spot and rung
        var wrong = Wrong(s, land, landed, first || retest);   // Sets.cs
        var knife = KnifeEdge(s, landed, land);   // Knife.cs: a knife-edge miss moves no rung and is not counted
        var counts = first && !_shown && !s.TargetSuspect && !knife;
        var (bad, again) = LearnVoid(s, dist);   // LearnVoid.cs: the wrong click or a moved mouse on a learn throw: repeated
        var passed = _tally.Record(counts, landed, _shown, s.Stage != "learn", Server.CurrentTime);
        _d.Row(CamRow(land, Weak(Aimed(new Dictionary<string, object?>
        {
            ["spot"] = spot, ["label"] = s.Label, ["nade"] = s.Nade, ["first"] = first, ["retest"] = retest, ["shown"] = _shown,
            ["land"] = land?.Select(c => Math.Round(c, 1)).ToArray(), ["dist"] = dist is { } x ? Math.Round(x, 1) : null,
            ["landed"] = landed, ["result"] = Result(landed, land, s), ["bounce_at"] = _back, ["how"] = how,
            ["secs"] = Math.Round(_thrownAt - _repStart, 2), ["stage"] = s.Stage, ["view"] = _view,
            ["why"] = landed ? null : _why, ["level"] = level, ["passed"] = passed,
            ["release_t"] = _releaseT is { } r ? Math.Round(r, 3) : null,
            ["paused_s"] = PausedS(), ["idle_s"] = IdleTotal(), ["drift"] = _drift?.Select(c => Math.Round(c, 1)).ToArray(),
            ["foreign_bursts"] = _foreign, ["leftover_smoke"] = _left, ["suspect"] = s.TargetSuspect,
            ["jump_ms"] = _jumpMs is { } jm ? Math.Round(jm) : null, ["click"] = _clickName, ["vz"] = Math.Round(_vz),
            ["wrong_lineup"] = wrong?.Label, ["pictured"] = Pictured(), ["learn_void"] = bad != null,
            ["hud_lines"] = HudLines(), ["technique"] = s.Technique,   // NadeDrill.Big.cs
            ["aim_at"] = Math.Round(AimReach(s)),   // AimWall.cs
        }, landed, s))));   // Bias.cs
        Promote(s, spot - 1, passed, up, landed);   // Promote.cs
        _d.Trace($"throw end ({how}): {(landed ? "landed" : "missed")}, {dist:0} units off");
        if (land != null)
        {
            var at = new Vector3(land[0], land[1], land[2]);
            Marks.Cross(at, landed ? Color.LimeGreen : Color.Red, 24f);
            if (!landed) Marks.Line(at, at + new Vector3(0, 0, 150f), Color.Red, 3f);
            FirstBounceMark(at);
            CamLand(land);
        }
        // what comes next on the ladder (Tally.Level)
        var help = again ? "\nAgain: on the exact angles" : passed ? "\nPASSED: next lineup" : _tally is { Try: 0, Retesting: false } && !knife ? "\nNext lineup" : "\n" + _tally.Next();
        BigResult(ResultText(how, landed, dist, "", bad), help, PauseS + (landed ? 0f : 1.5f));   // LearnVoid.cs, NadeDrill.Big.cs
        _proj = null;
        if (_d.TimeUp() || Over(session))
        {
            Finish(_d.TimeUp() ? "timeup" : "complete");
            return;
        }
        _phase = Phase.Pause;
        After(s, (counts || retest && !_shown) && !landed);   // a counted miss: its picture first (Picture.cs)
    }

    void Restart(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _tally == null || _d.Session is not { } session) return;
        if (skip) _tally.Skip();
        if (Over(session))
        {
            Finish("complete");
            return;
        }
        _proj = null;
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        CamOff();
        if (_d.Session is not { } s || _tally == null) return;
        Marks.Clear();
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["throws"] = _tally.Throws, ["spots"] = s.Spots.Count, ["idle_s"] = IdleTotal() });
    }
}
