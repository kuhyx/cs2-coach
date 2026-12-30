// StrafeDrill: counter-strafe at your own duel spots, on a local server.
//
// The coach writes csgo/strafedrill/session.json (coach.strafedrill: map, spots, minutes).
// Each rep: you stand where you stood when a killer opened fire on you in a match, with
// your gun, facing where he stood. Strafe (A-D only: W/S moves nothing; the W block, W only, S stops, StrafeDrill.Forward.cs). At a random moment while you move, a
// bot with the killer's gun comes in along the killer's own path from the demo (StrafeDrill.Bot.cs)
// to where he stood, and fights back after the killer's reaction time once he sees you. The plugin reads your speed at your first shot: above the gun's
// accurate speed (coach.analyze rule) is a moving shot; and your A/D keys: a counter-strafe is a tap of the other key. The rep ends when one of you dies,
// or at once (failed) when you fire any shot on the move, kill or no kill.
// StrafeDrill.Judge.cs (kuhy's picks 1797508443-0..6): how you stopped (counter, release, still),
// he only comes while you strafe ('parked' fails), random spot order by weight (weak spots more),
// away (no input 3 s or the scoreboard before he shows) pauses the rep and the clock (StrafeDrill.Away.cs),
// 2 moving fails in a row at a close pistol spot: his last 0.3 s on the HUD, he comes 1 s later (StrafeDrill.Streak.cs),
// a prefire under 0.12 s or a trade is no win, the bot gets faster while you win.
// Spots seeded from his DM moving shots: the bot's place traced along his view (StrafeDrill.Seed.cs).
//
// One JSON line per rep in csgo/strafedrill/results.jsonl; coach.strafedrill scores it
// (counter-strafed first shots %; the footer also shows moving and released). F6 (css_strafe_again) restarts the rep, F7 (css_strafe_next) skips.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill : BasePlugin
{
    public override string ModuleName => "StrafeDrill";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Counter-strafe at your duel spots: your speed at the first shot";

    const float MoveNeedS = 0.4f;    // strafe this long before he can appear
    const float FightS = 6f;         // a rep may run this long after he appears
    const float WaitS = 12f;         // no strafing this long: he is due anyway, so standing still parks the rep
    const float PauseS = 2.5f;
    const float AppearMinS = 0.3f, AppearMaxS = 3.5f;  // he comes this long after you moved: too wide to learn
    const float RepMaxS = WaitS + AppearMaxS + FightS + 1f;  // no rep runs longer, bot or no bot
    const float StrafeSpeed = 200f;  // self-test: the bot playing me strafes this fast
    const int HitgroupHead = 1;

    enum Phase { Idle, Wait, Live, Fight, Pause, Away, Done }

    Drill<Session> _d = null!;
    readonly Random _rng = new();
    Tally? _tally;
    Phase _phase = Phase.Idle;
    float _repStart, _movedS, _lastTick;
    float? _appearAt, _shownAt, _seenAt, _engageAt, _firstHitAt;
    float? _speed;
    bool? _head;
    bool _pendingStart, _missing, _arrived;
    float _walkOff;  // he enters this far along the killer's path (up to 30 %)

    public override void Unload(bool hotReload) { _d?.Unloaded(); Marks.Clear(); ScreenText.Clear(); }  // a reload: Marks.cs, the big HUD

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[] { "bot_join_team T", "bot_quota_mode normal", "bot_difficulty 3", "bot_kick", "bot_chatter off", "bot_quota 1", "bot_stop 1", "bot_dont_shoot 0" },
            NoSession = "StrafeDrill: no strafe session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _tally = _d.Session is { } s ? new Tally(s.Spots.Count, null, s.Spots.Select(x => x.Start).ToArray()) : null;
                if (_tally != null && _d.Kept<Tally.Saved>() is { } k) _tally.Load(k); else OpeningTake();
                Regone();
                _phase = Phase.Idle;
                _wBlock = false;  // Block() takes it up again
            },
            State = () => _tally?.Save(), SkipSpot = SkipAt, OnSkip = DropSpot,
            Begin = StartRep,
            HudBody = HudBody,
            BigHud = true,
            OneSentence = true,  // one big sentence at a time: StrafeDrill.Big.cs
            TestDelay = TestDelayS,  // StrafeDrill.TestSpeed.cs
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
        TestOnce();  // self-test: the close pistol spot once (StrafeDrill.Streak.cs)
        TapStart();  // the opening's tap-and-click reps (StrafeDrill.Taps.cs)
        Block();  // the W block: the session's second half (StrafeDrill.Forward.cs)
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
        if (!Seated(me, s)) return;  // a DM seed: the bot's place traced along his view (StrafeDrill.Seed.cs)
        Game.Equip(me, Game.Fragile(s.Me));
        Game.Place(me, s.Me);
        Hide(bot);
        _repStart = _lastTick = Server.CurrentTime;
        _movedS = 0;
        _appearAt = _shownAt = _seenAt = _engageAt = _firstHitAt = _speed = null;
        _head = null;
        _missing = false;
        ResetJudge(me, s);
        _fwd = PickForward(s);  // a W rep (StrafeDrill.Forward.cs)
        ResetBurst(s);  // every shot's speed (StrafeDrill.Burst.cs)
        ResetFollow(s);  // the follow-up after a first hit that left the bot alive (StrafeDrill.Follow.cs)
        ResetSpray(s);  // a long held spray ends the rep (StrafeDrill.Spray.cs)
        ResetAway(_repStart);
        ResetLook();  // his eye to the bot's chest (StrafeDrill.Blocked.cs)
        if (_d.Started == null) _d.Flash(TitleCard(), 4f);  // the title card
        _d.Started ??= DrillKit.Now();
        _phase = Phase.Wait;
        HoldRep();  // 2 close pistol moving fails in a row: he comes later (StrafeDrill.Streak.cs)
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Me.Weapon}"); });
    }

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartRep, TimerFlags.STOP_ON_MAPCHANGE);
    }

    void OnTick()
    {
        if (_phase == Phase.Away) Paused(Server.CurrentTime);  // StrafeDrill.Away.cs
        Rhythm();
        if (_phase is not (Phase.Wait or Phase.Live or Phase.Fight) || Current is not { } s) return;
        var now = Server.CurrentTime;
        var dt = now - _lastTick;
        _lastTick = now;
        // The clock first: a rep, and so the session's time, ends with no bot or no player too.
        if ((_shownAt is { } shown && now - shown > FightForS + s.Walk) || now - _repStart > RepMaxS + s.Walk)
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
        OneLine(me);  // A-D: W/S is taken out of his speed; a W rep: A/D (StrafeDrill.Forward.cs)
        var v = Sample(me, s.Limit, now);
        if (_phase == Phase.Wait)
        {
            Hide(bot);
            if (_d.Test) TestWait(me, s, now - _repStart);
            if (Away(me, now)) return;  // no input for 3 s, or the scoreboard: the rep waits
            if (v > s.Limit) _movedS += dt;
            if (_appearAt == null && (_movedS >= MoveNeedS || now - _repStart > WaitS))
                _appearAt = now + (float)(_heldS ?? 0) + AppearMinS + (float)_rng.NextDouble() * (AppearTopS - AppearMinS);
            if (_appearAt is not { } at || now < at) return;
            if (Strafing(s.Limit, now) is { } ago) Appear(bot, s, ago);  // only while you strafe: above the limit in the last 0.3 s (W rep: forward)
            else Parked(now);
            return;
        }
        if (TestSpam(s)) { TestPush(me, s, now - _repStart); TestFire(me, s, now); }  // self-test, a close pistol spot: it shoots on the move (TestBlock.cs)
        if (_d.Test && _phase == Phase.Fight) { TestBurstPush(me, s, now - _repStart); TestLateFight(me, s, now); TestSprayFire(me, s, now); }  // self-test: a burst that moves on; a late tap (LateTest.cs); a spray
        TapPin(me, bot);  // a tap rep: the bot on his crosshair line (StrafeDrill.Taps.cs)
        if (_phase != Phase.Live) return;
        if (_d.Test) { TestStrafe(me, s, now - _repStart); TestTapFire(me, s, now - _repStart); }  // keeps strafing until it stops to shoot; a tap rep: then clicks (Taps.cs)
        if (_engageAt is { } e && now >= e) { Engage("saw you"); return; }
        WalkIn(bot, s, now);
        TestHide(bot);  // self-test: a staged unseen rep (StrafeDrill.Unseen.cs)
        Look(me, bot, now);  // can he see him? (StrafeDrill.Blocked.cs)
        if (_seenAt == null && Game.Spotted(bot, me)) _seenAt = now;
        if (Game.Spotted(me, bot)) _engageAt = Math.Min(_engageAt ?? float.MaxValue, now + _tally!.React(s));
        _engageAt ??= _shownAt + s.Walk - _walkOff + _tally!.ShowFightS;  // he cannot see you from there: he comes anyway
    }

    void Engage(string why)
    {
        if (_tapRep) return;  // Taps.cs
        _phase = Phase.Fight;
        TestLetGo();  // self-test: the bot fights on its own, its keys let go (StrafeDrill.FollowTest.cs)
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
            BurstShot(speed);  // every shot's speed (StrafeDrill.Burst.cs)
            FollowShot(me, speed);  // StrafeDrill.Follow.cs
            if (first || speed > s.Limit) _speed = speed;  // the shot judged: the first, or a moving one
            if (first) _stop = StopKind(s.Limit, speed, Server.CurrentTime, s.CounterOnly);
            if (first) TowardShot(me);
            if (speed > s.Limit) Missed(s.Limit, speed, Server.CurrentTime);  // near miss: over by, ms early
            _d.Trace($"{(first ? $"first shot ({_stop})" : "shot")} at {speed:0} u/s (limit {s.Limit})");
            if (speed > s.Limit || (first && TooSoon(s, Server.CurrentTime)))
            {
                if (s.ClosePistol) Trail(speed, Server.CurrentTime);  // his last 0.3 s, for the streak's HUD
                EndRep("moving");  // any shot on the move fails the rep, kill or no kill
                return HookResult.Continue;
            }
            if (first && TapShot()) return HookResult.Continue;  // a tap rep ends at its first shot (StrafeDrill.Taps.cs)
            SprayShot(s, Server.CurrentTime);  // StrafeDrill.Spray.cs
        }
        if (_phase == Phase.Live) _engageAt ??= Server.CurrentTime + _tally!.React(s);
        return HookResult.Continue;
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        if (_phase is not (Phase.Live or Phase.Fight)) return HookResult.Continue;
        if (_d.IsMe(e.Attacker) && _d.IsBot(e.Userid))
        {
            FollowHurt(e.Health, _firstHitAt == null);  // StrafeDrill.Follow.cs
            _firstHitAt ??= Server.CurrentTime;
            _head ??= e.Hitgroup == HitgroupHead;
            _firstGroup ??= e.Hitgroup;  // its place: StrafeDrill.First.cs
            _firstDmg ??= e.DmgHealth;
            _dmgDealt += e.DmgHealth;
            HitSeen();  // seen: StrafeDrill.Hit.cs
            if (_phase == Phase.Live) Engage("got hit");
        }
        else if (_d.IsMe(e.Userid)) _dmgTaken += e.DmgHealth;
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

    void Restart(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _tally == null) return;
        Server.ExecuteCommand("bot_stop 1");
        if (_phase == Phase.Away) Back(Server.CurrentTime);
        if (skip) _tally.Skip();
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        if (_d.Session is not { } s || _tally == null) return;
        _d.Console(_tally.Footer(0)); EarlyEnd();  // Shown.cs; the HUD says only "Session over" (StrafeDrill.Big.cs)
        _d.Row(GoalEnd(new Dictionary<string, object?> { ["event"] = why, ["reps"] = _tally.Reps, ["spots"] = s.Spots.Count }));  // StrafeDrill.Goal.cs
    }
}
