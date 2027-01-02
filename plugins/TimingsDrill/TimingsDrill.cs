// TimingsDrill: from your spawn to where you die, as fast as the route allows, on a local server.
//
// The coach writes csgo/timingsdrill/session.json (coach.timingsdrill: routes, per_route,
// laps, countdown). Each run: you stand frozen at the spawn pose of the round the route
// came from, with the knife; a 3-2-1 countdown, then go. The clock stops when the game puts
// you in the route's place (your pawn's LastPlaceName) or you are within the radius of
// where you entered it in the match. On pace: at most par_s + tol_s (par: the route at
// 250 u/s). Self-test: the bot playing you is moved along the route's path (DrillCore's
// Path16), which arrives at par. For the first DriveS it is pushed (a velocity, Game.Push)
// rather than teleported, so a freeze that never came off leaves it at the spawn.
//
// Unfrozen check: each run row keeps the pawn's MoveType/m_nActualMoveType on the first run
// tick and DriveS in ("move": ["WALK/WALK", "WALK/WALK"]) and how far it got by then (walk_u).
// A Freeze(false) that left him frozen shows there, even when a teleport still got him there.
//
// Never moved (StillU from the spawn pose StillS into the run): no timeout but a "no_move" row,
// not counted; he is frozen again and the run starts over. Two in a row end the session ("afk"):
// a frozen or away player no longer times out the whole route list (review 1797511349).
//
// One JSON line per run in csgo/timingsdrill/results.jsonl; coach.timingsdrill scores it
// (routes on pace). F6 (css_timing_again) runs it again, F7 (css_timing_next) skips the route.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace TimingsDrill;

public sealed partial class TimingsDrill : BasePlugin
{
    public override string ModuleName => "TimingsDrill";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Your routes from spawn, timed against the fastest walk";

    const float PauseS = 3f, StillS = 3f, StillU = 50f, DriveS = 0.5f;

    enum Phase { Idle, Count, Run, Pause, Done }

    Drill<Session> _d = null!;
    Tally? _tally;
    Phase _phase = Phase.Idle;
    float _countStart, _runStart, _far, _walkU;
    readonly List<string> _move = new();   // MoveType/ActualMoveType: first run tick, DriveS in
    int _noMoves;   // no_move rows in a row
    bool _pendingStart;
    string _ended = "";

    public override void Unload(bool hotReload) { _d?.Unloaded(); Marks.Clear(); ScreenText.Clear(); }  // a reload: Marks.cs

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[] { "bot_kick", "bot_quota 0", "bot_quota_mode normal", "bot_chatter off", "bot_stop 1" },
            TestBots = new[] { "bot_add_ct" },
            NoSession = "No timings session here: start it from the coach",
            OnSession = _ =>
            {
                _tally = _d.Session is { } s ? new Tally(s.Routes.Count, s.PerRoute) : null;
                if (_tally != null && _d.Kept<Tally.Saved>() is { } k) _tally.Load(k);
                foreach (var i in _d.Gone) _tally?.Remove(i);  // skipped before a reload
                if (_tally is { } t && t.Gone(t.Current)) t.Skip();
                _phase = Phase.Idle;
            },
            State = () => _tally?.Save(),
            SkipSpot = () => _tally == null || _phase is Phase.Done or Phase.Idle ? null : (_tally.Current, Current?.Label ?? "", _phase is Phase.Run),
            OnSkip = i => _tally?.Remove(i) == true && Skipped(),
            Begin = StartRep,
            HudBody = HudBody,  // Big.cs
            BigHud = true,
            OneSentence = true,
            InRep = () => _phase is Phase.Count or Phase.Run,  // DrillCore ChatTurn.cs
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        AddCommand("css_timing_again", "TimingsDrill: this run again", (p, _) => Restart(skip: false));
        AddCommand("css_timing_next", "TimingsDrill: next route", (p, _) => Restart(skip: true));
        _d.Load(hotReload);
    }

    Route? Current => _d.Session is { Routes.Count: > 0 } s && _tally != null ? s.Routes[_tally.Current] : null;

    void StartRep()
    {
        _pendingStart = false;
        if (_phase == Phase.Done || Current is not { } r) return;
        var me = _d.Me();
        _d.Trace($"start run: route {_tally!.Current + 1} run {_tally.Run + 1}, me {me?.PlayerName}/{me?.Team}");
        if (me == null) return;
        if (me.Team != CsTeam.CounterTerrorist) me.ChangeTeam(CsTeam.CounterTerrorist);
        if (!me.PawnIsAlive)
        {
            me.Respawn();
            Later(0.3f);
            return;
        }
        me.RemoveWeapons();
        me.GiveNamedItem("weapon_knife");   // 250 u/s: par's speed
        Game.Place(me, r.Start);
        Game.Freeze(me, true);
        _countStart = Server.CurrentTime;
        _d.Started ??= DrillKit.Now();
        ConsoleLine(r);
        _phase = Phase.Count;
    }

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartRep, TimerFlags.STOP_ON_MAPCHANGE);
    }

    float CountLeft => (_d.Session?.Countdown ?? 3) - (Server.CurrentTime - _countStart);

    void OnTick()
    {
        if (_phase is not (Phase.Count or Phase.Run) || Current is not { } r || _d.Me() is not { } me) return;
        var now = Server.CurrentTime;
        if (_phase == Phase.Count)
        {
            if (CountLeft > 0) return;
            Game.Freeze(me, false);
            _runStart = now;
            _far = _walkU = 0;
            _move.Clear();
            _phase = Phase.Run;
            _d.Flash("GO", 1f);
            _d.Trace("go");
            return;
        }
        var t = now - _runStart;
        // Self-test: the bot stands still once before each of its first test_still runs (a no_move).
        var still = _tally!.Runs < (_d.Session?.TestStill ?? 0) && _noMoves == 0;
        var pawn = me.PlayerPawn.Value;
        if (pawn != null && (_move.Count == 0 || (_move.Count == 1 && t >= DriveS))) Sample(pawn, r, t);
        if (_d.Test && !still)
        {
            var q = Path16.At(r.Path, t);
            if (t < DriveS) Game.Push(me, q.Vx, q.Vy);   // walks only if really unfrozen
            else Game.Move(me, q);
        }
        if (pawn?.AbsOrigin is { } o) _far = Math.Max(_far, r.FromStart(o.X, o.Y, o.Z));
        if (pawn?.AbsOrigin is { } a && r.Arrived(pawn.LastPlaceName, a.X, a.Y, a.Z))
        {
            _d.Trace($"arrived: place {pawn.LastPlaceName}, at {a.X:0},{a.Y:0},{a.Z:0}");
            EndRun(t, timeout: false);
        }
        else if (t > StillS && _far < StillU) NoMove(me, t);
        else if (t > r.MaxS) EndRun(t, timeout: true);
    }

    /// <summary>MoveType/ActualMoveType now (WALK/WALK: free to move); at DriveS also how far he got.</summary>
    void Sample(CCSPlayerPawn pawn, Route r, float t)
    {
        static string N(MoveType_t m) => m.ToString().Replace("MOVETYPE_", "");
        _move.Add($"{N(pawn.MoveType)}/{N(pawn.ActualMoveType)}");
        if (_move.Count == 2 && pawn.AbsOrigin is { } o) _walkU = r.FromStart(o.X, o.Y, o.Z);
        _d.Trace($"move type {t:0.00}s into the run: {_move[^1]}" + (_move.Count == 2 ? $", {_walkU:0}u from the start" : ""));
    }

    Dictionary<string, object?> RunRow(Route r, float secs, bool ok, string result) => new()
    {
        ["route"] = _tally!.Current + 1, ["label"] = r.Label, ["place"] = r.Place, ["secs"] = Math.Round(secs, 2),
        ["par_s"] = r.ParS, ["tol_s"] = r.TolS, ["match_s"] = r.MatchS, ["ok"] = ok, ["result"] = result,
        ["move"] = _move.ToArray(), ["walk_u"] = Math.Round(_walkU, 1),
    };

    void NoMove(CCSPlayerController me, float secs)
    {
        if (_tally == null || Current is not { } r) return;
        _noMoves++;
        var row = RunRow(r, secs, false, "no_move");
        row["far_u"] = Math.Round(_far, 1);
        var end = _noMoves >= 2 || _d.TimeUp();
        Told(row, (end ? Over(_d.TimeUp() ? "timeup" : "afk") : Again) + $"\nyou got {_far:0}u from the spawn in {secs:0.0}s: frozen? F6 runs it again", PauseS);
        _d.Row(row);
        _d.Trace($"no move: {_far:0.0}u from the start in {secs:0.00}s, {_noMoves} in a row");
        Game.Freeze(me, true);
        if (end)
        {
            Finish(_d.TimeUp() ? "timeup" : "afk");
            return;
        }
        _phase = Phase.Pause;
        Later(PauseS);
    }

    void EndRun(float secs, bool timeout)
    {
        if (_d.Session is not { } session || _tally == null || Current is not { } r) return;
        var ok = !timeout && r.OnPace(secs);
        var result = timeout ? "timeout" : ok ? "on pace" : "slow";
        _noMoves = 0;
        var row = RunRow(r, secs, ok, result);
        Told(row, Result(r, secs, result), PauseS);
        _d.Row(row);
        _tally.Record(ok);
        _d.Trace($"run end: {result} in {secs:0.00}s (par {r.ParS}s)");
        if (_d.TimeUp() || _tally.Done(session.Laps))
        {
            Finish(_d.TimeUp() ? "timeup" : "complete");
            return;
        }
        _phase = Phase.Pause;
        Later(PauseS);
    }

    bool Skipped()  // !skip (DrillCore Skip.cs): the route dropped, on to the next
    {
        Restart(skip: true);
        return true;
    }

    void Restart(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _tally == null || _d.Session is not { } session) return;
        if (skip) _tally.Skip();
        if (_tally.Done(session.Laps))
        {
            Finish("complete");
            return;
        }
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        _ended = why;
        if (_d.Me() is { } me) Game.Freeze(me, false);
        if (_d.Session is not { } s || _tally == null) return;
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["runs"] = _tally.Runs, ["routes"] = s.Routes.Count });
        _d.Console(Over(why) + " | " + _tally.Footer(_d.SecondsLeft()));
    }
}
