// StrafeDrill: counter-strafe at your own duel spots, on a local server.
//
// The coach writes csgo/strafedrill/session.json (coach.strafedrill: map, spots, minutes).
// Each rep: you stand where you stood when a killer opened fire on you in a match, with
// your gun, facing where he stood. Strafe (A-D only: W/S moves nothing). At a random moment while you move, a
// bot appears where the killer stood, with his gun, and fights back after the killer's
// own reaction time. The plugin reads your speed at your first shot: above the gun's
// accurate speed (coach.analyze rule) is a moving shot. The rep ends when one of you dies,
// or at once (failed) when you fire any shot on the move, kill or no kill.
//
// One JSON line per rep in csgo/strafedrill/results.jsonl; coach.strafedrill scores it
// (moving first shots %). F6 (css_strafe_again) restarts the rep, F7 (css_strafe_next) skips.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace StrafeDrill;

public sealed class StrafeDrill : BasePlugin
{
    public override string ModuleName => "StrafeDrill";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Counter-strafe at your duel spots: your speed at the first shot";

    const float MoveNeedS = 0.4f;    // strafe this long before he can appear
    const float FightS = 6f;         // a rep may run this long after he appears
    const float WaitS = 12f;         // no strafing this long: he appears anyway
    const float PauseS = 2.5f;
    const float ShowFightS = 1.5f;  // he fights this long after he appeared, seen or not
    const float RepMaxS = WaitS + 2f + FightS + 1f;  // no rep runs longer, bot or no bot
    const float StrafeSpeed = 200f;  // self-test: the bot playing me strafes this fast
    const int HitgroupHead = 1;

    enum Phase { Idle, Wait, Live, Fight, Pause, Done }

    Drill<Session> _d = null!;
    readonly Random _rng = new();
    Tally? _tally;
    Phase _phase = Phase.Idle;
    float _repStart, _movedS, _lastTick;
    float? _appearAt, _shownAt, _engageAt, _firstHitAt;
    float? _speed;
    bool? _head;
    bool _pendingStart, _missing, _warned;

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[] { "bot_join_team T", "bot_quota_mode normal", "bot_difficulty 3", "bot_chatter off", "bot_quota 1", "bot_stop 1" },
            NoSession = "StrafeDrill: no strafe session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _tally = _d.Session is { } s ? new Tally(s.Spots.Count) : null;
                _phase = Phase.Idle;
            },
            Begin = StartRep,
            HudBody = HudBody,
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterEventHandler<EventPlayerHurt>(OnHurt);
        RegisterEventHandler<EventPlayerDeath>(OnDeath);
        RegisterEventHandler<EventWeaponFire>(OnFire);
        AddCommand("css_strafe_again", "StrafeDrill: this rep again", (p, _) => Restart(skip: false));
        AddCommand("css_strafe_next", "StrafeDrill: next spot", (p, _) => Restart(skip: true));
        _d.Load(hotReload);
    }

    Spot? Current => _d.Session is { Spots.Count: > 0 } s && _tally != null ? s.Spots[_tally.Current] : null;

    void StartRep()
    {
        _pendingStart = false;
        if (_phase == Phase.Done || Current is not { } s) return;
        var me = _d.Me();
        var bot = _d.Bot();
        _d.Trace($"start rep: phase {_phase}, me {me?.PlayerName}/{me?.Team}, bot {bot?.PlayerName}/{bot?.Team}");
        if (_d.TimeUp())  // every start asks: a rep that is only ever restarted ends on time too
        {
            Finish("timeup");
            return;
        }
        if (me == null)
        {
            Later(1f);  // he left: back when he is in, or time's up
            return;
        }
        if (bot == null)
        {
            Server.ExecuteCommand(_d.Test ? "bot_add_t" : "bot_quota 1");
            Later(1f);
            return;
        }
        if (me.Team != CsTeam.CounterTerrorist) me.ChangeTeam(CsTeam.CounterTerrorist);
        if (bot.Team != CsTeam.Terrorist) bot.ChangeTeam(CsTeam.Terrorist);
        Server.ExecuteCommand("bot_stop 1");
        if (!me.PawnIsAlive || !bot.PawnIsAlive)
        {
            if (!me.PawnIsAlive) me.Respawn();
            if (!bot.PawnIsAlive) bot.Respawn();
            Later(0.3f);
            return;
        }
        Game.Equip(me, s.Me);
        Game.Place(me, s.Me);
        Hide(bot);
        _repStart = _lastTick = Server.CurrentTime;
        _movedS = 0;
        _appearAt = _shownAt = _engageAt = _firstHitAt = _speed = null;
        _head = null;
        _missing = _warned = false;
        _d.Started ??= DrillKit.Now();
        _phase = Phase.Wait;
        _d.Flash("Strafe (A-D). He comes out when you move.", 2f);
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Me.Weapon}"); });
    }

    /// <summary>The bot waits out of sight, far below the spot (no death, no kill feed). Freeze
    /// alone does not hold a bot there: he fell to the world's floor and died after 5.7 s, so a
    /// rep that waited for a strafe that long restarted forever (live, 2026-12-15). OnTick
    /// puts him back every tick while he waits.</summary>
    void Hide(CCSPlayerController bot)
    {
        if (Current?.Killer.Pos is not { Length: 3 } p) return;
        Game.Move(bot, new Pose(p[0], p[1], p[2] - 4000f, 0, 0, 0, 0, 0));
        Game.Freeze(bot, true);
    }

    void Show(CCSPlayerController bot, Spot s)
    {
        Game.Freeze(bot, false);
        Game.Equip(bot, s.Killer);
        Game.Place(bot, s.Killer);
        _shownAt = Server.CurrentTime;
        _phase = Phase.Live;
        _d.Trace($"he appears after {_shownAt - _repStart:0.0}s");
    }

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartRep, TimerFlags.STOP_ON_MAPCHANGE);
    }

    void OnTick()
    {
        if (_phase is not (Phase.Wait or Phase.Live or Phase.Fight) || Current is not { } s) return;
        var now = Server.CurrentTime;
        var dt = now - _lastTick;
        _lastTick = now;
        // The clock first: a rep, and so the session's time, ends with no bot or no player too.
        if ((_shownAt is { } shown && now - shown > FightS) || now - _repStart > RepMaxS)
        {
            EndRep("timeout");
            return;
        }
        var me = _d.Me();
        var bot = _d.Bot();
        if (me == null || bot == null)
        {
            if (!_missing) _d.Trace($"{_phase}: no {(me == null ? "player" : "bot")}, the rep waits for its clock");
            _missing = true;
            return;
        }
        if (Game.SideOnly(me) && !_warned)  // the drill is A-D: W/S is taken out of his speed
        {
            _warned = true;
            _d.Flash("A-D only: W and S do nothing here.", 1.5f);
        }
        if (_phase == Phase.Wait)
        {
            Hide(bot);
            if (_d.Test) TestStrafe(me, s, now - _repStart);
            if (Game.Speed(me) > s.Limit) _movedS += dt;
            if (_appearAt == null && (_movedS >= MoveNeedS || now - _repStart > WaitS))
                _appearAt = now + 0.3f + (float)_rng.NextDouble() * 1.7f;
            if (_appearAt is { } at && now >= at) Show(bot, s);
            return;
        }
        if (_phase != Phase.Live) return;
        if (_d.Test) TestStrafe(me, s, now - _repStart);  // keeps strafing until it stops to shoot
        if (_engageAt is { } e && now >= e) { Engage("saw you"); return; }
        if (Game.Spotted(me, bot)) _engageAt ??= now + s.ReactS;
        _engageAt ??= _shownAt + ShowFightS;  // he cannot see you from there: he comes anyway
    }

    /// <summary>Self-test: the bot playing me strafes left-right across the line to him; once he
    /// shows, every other rep it stops dead first (a counter-strafe), so both outcomes show.</summary>
    void TestStrafe(CCSPlayerController me, Spot s, float t)
    {
        if (s.Me.Pos is not { Length: 3 } p || s.Me.Ang is not { Length: 2 } a) return;
        var stop = _phase == Phase.Live && _tally!.Reps % 2 == 0;
        var yaw = a[1] * MathF.PI / 180f;
        var dir = MathF.Sin(t * MathF.PI / 0.6f) >= 0 ? 1f : -1f;   // flip every 0.6 s
        var v = stop ? 0f : StrafeSpeed * dir;
        if (_phase == Phase.Live && stop && Game.Speed(me) < 1f) return;
        var off = 40f * MathF.Sin(t * MathF.PI / 0.6f);
        Game.Move(me, new Pose(p[0] - MathF.Sin(yaw) * off, p[1] + MathF.Cos(yaw) * off, p[2], a[1], a[0],
            -MathF.Sin(yaw) * v, MathF.Cos(yaw) * v, 0));
    }

    void Engage(string why)
    {
        _phase = Phase.Fight;
        _d.Trace("engage: " + why);
        Server.ExecuteCommand("bot_stop 0");
    }

    HookResult OnFire(EventWeaponFire e, GameEventInfo info)
    {
        if (_phase is not (Phase.Live or Phase.Fight) || !_d.IsMe(e.Userid) || e.Weapon.Contains("knife") || Current is not { } s)
            return HookResult.Continue;
        if (e.Userid is { } me)
        {
            var speed = Game.Speed(me);
            var first = _speed == null;
            if (first || speed > s.Limit) _speed = speed;  // the shot judged: the first, or a moving one
            _d.Trace($"{(first ? "first shot" : "shot")} at {speed:0} u/s (limit {s.Limit})");
            if (speed > s.Limit)
            {
                EndRep("moving");  // any shot on the move fails the rep, kill or no kill
                return HookResult.Continue;
            }
        }
        if (_phase == Phase.Live) _engageAt ??= Server.CurrentTime + s.ReactS;
        return HookResult.Continue;
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        if (_phase is not (Phase.Live or Phase.Fight)) return HookResult.Continue;
        if (_d.IsMe(e.Attacker) && _d.IsBot(e.Userid))
        {
            _firstHitAt ??= Server.CurrentTime;
            _head ??= e.Hitgroup == HitgroupHead;
            if (_phase == Phase.Live) Engage("got hit");
        }
        return HookResult.Continue;
    }

    HookResult OnDeath(EventPlayerDeath e, GameEventInfo info)
    {
        if (_phase is not (Phase.Wait or Phase.Live or Phase.Fight) || e.Userid == null) return HookResult.Continue;
        if (_d.IsMe(e.Userid)) EndRep("lost");
        else if (_d.IsMe(e.Attacker)) EndRep("won", e.Headshot);
        else
        {
            _d.Trace($"{e.Userid.PlayerName} died in {_phase} (by {e.Attacker?.PlayerName ?? "the world"}): the rep again");
            Restart(skip: false);
        }
        return HookResult.Continue;
    }

    void EndRep(string result, bool headshot = false)
    {
        if (_d.Session is not { } session || _tally == null || Current is not { } s) return;
        var won = result == "won";
        _head ??= won ? headshot : null;
        bool? moving = _speed is { } v ? v > s.Limit : null;
        _d.Row(new Dictionary<string, object?>
        {
            ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["result"] = result, ["won"] = won,
            ["speed"] = _speed is { } sp ? Math.Round(sp, 1) : null, ["limit"] = s.Limit, ["moving"] = moving,
            ["react_s"] = _firstHitAt is { } h && _shownAt is { } w ? Math.Round(h - w, 3) : null,
            ["head"] = _head, ["dist"] = s.Dist, ["weapon"] = s.Me.Weapon,
            ["secs"] = Math.Round(Server.CurrentTime - _repStart, 2),
        });
        _tally.Record(moving);
        _d.Trace($"rep end: {result}, speed {_speed}, moving {moving}");
        var shot = _speed is { } x ? $"shot at {x:0} u/s: {(moving == true ? "MOVING" : "stopped")}" : "no shot";
        _d.Flash((won ? "WON" : result == "lost" ? "LOST" : result == "moving" ? "FAILED" : "Time") + " · " + shot, PauseS);
        Server.ExecuteCommand("bot_stop 1");
        if (_d.TimeUp() || _tally.Done(session.Laps))
        {
            Finish(_d.TimeUp() ? "timeup" : "complete");
            return;
        }
        _phase = Phase.Pause;
        Later(PauseS);
    }

    void Restart(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _tally == null) return;
        Server.ExecuteCommand("bot_stop 1");
        if (skip) _tally.Skip();
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        if (_d.Session is not { } s || _tally == null) return;
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["reps"] = _tally.Reps, ["spots"] = s.Spots.Count });
    }

    string HudBody()
    {
        if (_tally == null || Current is not { } s) return "StrafeDrill: no lost duels with a trace on this map yet";
        if (_phase == Phase.Done) return $"Session over · {_tally.Footer(0)}";
        return _tally.Line(s) + "\n" + _tally.Footer(_d.SecondsLeft());
    }
}
