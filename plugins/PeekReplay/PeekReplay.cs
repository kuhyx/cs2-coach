// PeekReplay: your lost duels from Premier demos, replayed on a local dedicated server.
//
// The coach writes csgo/peekreplay/session.json (map, spots, wins needed, minutes) and
// starts the server. Each rep: you stand where you stood 4 s before you died, with your
// gun at 1 HP, no armor (Game.Fragile, checked a tick later: PeekReplay.Hp.cs); one expert bot is the
// killer, with his gun, at 100 HP, 100 armor and a helmet (Game.Sturdy). The bot walks and looks
// the way he did (his recorded path, interpolated to the tick) until he opened fire in
// the match, saw you for his reaction time, heard you shoot, or got hit. Then he fights
// for real, on a leash at his spot (PeekReplay.Leash.cs). The rep ends when one of you dies, his spray misses
// ("spray_miss", PeekReplay.Spray.cs), he spams a pistol at range ("pistol_spam", PeekReplay.Pistol.cs;
// no_followup: Follow.cs; all losses) or after a timeout, told by its cause; the
// next spot comes up on its own, once he is there (PeekReplay.Away.cs: not in a menu).
// A spot is cleared by N wins with the first hit on the head in its last 3 reps (Recent.cs), the first shot
// not on the move (PeekReplay.Stop.cs: his speed and how he stopped, in each row; PeekReplay.Sight.cs:
// its game times, for the demo parser). All cleared: if another map has duels not cleared today (session
// more_maps), "complete": the coach starts that map (coach.refill); else the next lap, of the spots he
// missed, each N head-first wins in a row, until time up.
//
// Every rep is one JSON line in csgo/peekreplay/results.jsonl; coach.peekreplay scores it.
// The parts every drill shares (session, ready file, result lines, test bots, HUD) are
// plugins/DrillCore (the _d object); this file is the peek drill itself.
// A miss serves its spot again at once, up to 3 tries in a row (Model.cs Progress.Next).
// After a timeout_unseen or 2 losses in a row on a spot, its next 2 reps show where the fight was (PeekReplay.Hint.cs).
// F6 (css_peek_again) restarts the current rep, F7 (css_peek_next) skips the spot.
// No shooting between reps: his weapons held safe outside reps (PeekReplay.Safety.cs).
// Once a spot has a counted win, the killer's timing varies (PeekReplay.Jitter.cs).
// Off the match gun in a rep, he is put back on it; its win doesn't count (PeekReplay.Gun.cs).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Commands;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay : BasePlugin
{
    public override string ModuleName => "PeekReplay";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Replays your lost duels against a bot that moves like your killer did";

    const float RepExtraS = 8f;     // a rep may run this long after the recorded death
    const float PauseS = 2.5f;      // between reps: the result stays on screen
    const float BotLeadS = 0.15f;   // engage this much before his first recorded shot (bot aim time)
    const int HitgroupHead = 1;

    enum Phase { Idle, Replay, Fight, Pause, Wait, Done }

    Drill<Session> _d = null!;
    Progress? _progress;
    Phase _phase = Phase.Idle;
    float _repStart;
    float? _seenSince, _engageAt;
    string? _engageReason;
    bool? _firstHead;
    bool _oneShot;  // his first hit killed: an AWP body shot is as good as a head (kuhy, 2026-12-18)
    int _myHits;
    bool _pendingStart;

    public override void Unload(bool hotReload) => Marks.Clear();  // a reload: Marks.cs

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = BotCommands,
            NoSession = "PeekReplay: no peek session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _progress = _d.Session == null ? null : new Progress(_d.Session.Spots.Count, _d.Session.WinsNeeded, _d.Session.LapWins, _d.Session.StartSpot - 1);
                if (_progress != null && _d.Kept<Progress.Saved>() is { } k) _progress.Load(k);
                _safety = new Safety();
                _phase = Phase.Idle;
            },
            State = () => _progress?.Save(),
            Begin = StartRep,
            HudBody = HudBody,
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterEventHandler<EventPlayerHurt>(OnHurt);
        RegisterEventHandler<EventPlayerDeath>(OnDeath);
        RegisterEventHandler<EventWeaponFire>(OnFire);
        AddCommand("css_peek_again", "PeekReplay: this rep again", (p, _) => Restart(skip: false));
        AddCommand("css_peek_next", "PeekReplay: next spot", (p, _) => Restart(skip: true));
        if (hotReload) _inputAt = Server.CurrentTime;  // a new build mid-session: no pause for it
        _d.Load(hotReload);
    }

    // ---- setup: one bot (the killer) on T, frozen until a rep starts
    static readonly string[] BotCommands =
        { "bot_join_team T", "bot_quota_mode normal", "bot_difficulty 3", "bot_kick", "bot_chatter off", "bot_quota 1", "bot_stop 1" };

    Spot? Current => _d.Session is { } s && _progress != null && _progress.Count > 0 ? s.Spots[_progress.Current] : null;

    // ---- a rep

    void StartRep()
    {
        _pendingStart = false;
        if (_phase == Phase.Done || Current == null) return;
        var me = _d.Me();
        var bot = _d.Bot();
        _d.Trace($"start rep: phase {_phase}, me {me?.PlayerName}/{me?.Team}/{me?.PawnIsAlive}, bot {bot?.PlayerName}/{bot?.Team}/{bot?.PawnIsAlive}");
        if (me == null) return;  // starts when the player is in (OnConnect)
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
            _settleUntil = Server.CurrentTime + SettleS;
            Later(0.3f);
            return;
        }
        if (Away(Server.CurrentTime)) return;  // in a menu or away: the rep waits for him (Waiting)
        Place(me, bot, Current);
    }

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartRep, TimerFlags.STOP_ON_MAPCHANGE);
    }

    void Place(CCSPlayerController me, CCSPlayerController bot, Spot s)
    {
        _repStart = Server.CurrentTime;
        RepAway(_repStart);
        ResetStop();
        ResetSight();  // PeekReplay.Sight.cs
        ResetDuel();   // PeekReplay.Duel.cs
        ResetLeash();  // PeekReplay.Leash.cs
        _idleRow = _safety.Take(me);  // before his fresh gun (PeekReplay.Safety.cs)
        var body = Body(s.Me);  // 1 HP, no armor (PeekReplay.Hp.cs)
        Game.Equip(me, body);
        Game.Equip(bot, _d.Test ? s.Killer : Game.Sturdy(s.Killer));  // 100 HP, 100 armor (self-test: as in the match)
        ResetSpray(bot);  // after ResetStop and the bot's Equip: PeekReplay.Spray.cs
        ResetGun(bot);  // PeekReplay.Gun.cs
        Game.Place(me, s.Me);
        Vary(s);
        Game.Move(bot, KillerAt(s, _repStart));
        Vitals(me, body);
        _seenSince = _engageAt = null;
        _engageReason = null;
        _firstHead = null;
        _oneShot = false;
        _myHits = 0;
        _d.Started ??= DrillKit.Now();
        _phase = Phase.Replay;
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Me.Weapon}"); });
        Hint(s);  // after a timeout_unseen or 2 losses in a row: where the fight was (PeekReplay.Hint.cs)
    }

    void OnTick()
    {
        if (_phase is not (Phase.Replay or Phase.Fight)) Unarmed();  // PeekReplay.Safety.cs
        if (_phase == Phase.Done || Current is not { } s) return;
        var now = Server.CurrentTime;
        var me = _d.Me();
        var keys = me == null ? 0 : Watch(me, now);
        if (_phase == Phase.Wait) Waiting(keys, now);
        if (_phase is not (Phase.Replay or Phase.Fight)) return;
        if (me != null) Sample(me, s, keys, now);  // his speed and keys: how he stops (PeekReplay.Stop.cs)
        if (now - _repStart > _timing.Cap(s, RepExtraS))
        {
            EndRep(Timeout(now));
            return;
        }
        var bot = _d.Bot();
        if (me == null || bot == null) return;
        OnGun(me, s, now);  // PeekReplay.Gun.cs
        Exposure(me, bot, s, now);  // PeekReplay.Expose.cs
        if (Stayed(me, bot, now)) return;  // Miss.cs
        _seen = _seen || Game.Spotted(me, bot) || Game.Spotted(bot, me);
        FirstSight(me, bot, now);  // PeekReplay.Sight.cs
        BotSaw(me, bot, now);      // PeekReplay.Duel.cs
        if (_phase == Phase.Fight) Leash(bot);  // he stays at the duel (PeekReplay.Leash.cs)
        if (_phase != Phase.Replay) return;
        var t = PathT(s, now);
        if (TestAfk)
        {
            Game.Move(bot, KillerAt(s, now));  // self-test: the bot playing me is away, nobody engages
            return;
        }
        if (t >= s.EngageT - BotLeadS) { Engage("his shot"); return; }
        if (_engageAt is { } at && now >= at) { Engage("heard you"); return; }
        if (Game.Spotted(me, bot))
        {
            _seenSince ??= now;
            if (now - _seenSince >= _timing.ReactS) { Engage("saw you"); return; }
        }
        else
        {
            _seenSince = null;
        }
        if (_d.Test && s.MeFrames.Count > 1) Game.Move(me, TestHold(Path16.At(s.MeFrames, t)));
        Game.Move(bot, KillerAt(s, now));
    }

    void Engage(string why)
    {
        _phase = Phase.Fight;
        _engageReason = why;
        Anchor(_d.Bot());
        _d.Trace("engage: " + why);
        Server.ExecuteCommand("bot_stop 0");
    }

    HookResult OnFire(EventWeaponFire e, GameEventInfo info)
    {
        IdleFire(e);
        if (_phase is (Phase.Replay or Phase.Fight) && _d.IsBot(e.Userid)) BotFired(e.Weapon, Server.CurrentTime);
        if (_phase is not (Phase.Replay or Phase.Fight) || !_d.IsMe(e.Userid) || e.Weapon.Contains("knife")) return HookResult.Continue;
        _shots++;
        _inputAt = Server.CurrentTime;
        _shotGt ??= Server.CurrentTime;
        if (e.Userid is { } me && Current is { } c)
        {
            FirstShot(me, c, Server.CurrentTime);
            if (ShotEnds(me, e.Weapon, Server.CurrentTime) is { } end) { EndRep(end); return HookResult.Continue; }  // Spray.cs, Pistol.cs
        }
        if (_phase == Phase.Replay && Current is { } s) _engageAt ??= Server.CurrentTime + _timing.ReactS;
        return HookResult.Continue;
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        if (_phase is not (Phase.Replay or Phase.Fight)) return HookResult.Continue;
        if (_d.IsMe(e.Attacker) && _d.IsBot(e.Userid)) _dmgDealt += e.DmgHealth;  // PeekReplay.Duel.cs
        if (_d.IsMe(e.Attacker) && _d.IsBot(e.Userid) && !TestNoHit())
        {
            _firstHead ??= TestHead(e.Hitgroup == HitgroupHead);
            if (_myHits == 0) _oneShot = FirstHit(e.Health);
            _myHits++;
            if (_phase == Phase.Replay) Engage("got hit");
        }
        return HookResult.Continue;
    }

    HookResult OnDeath(EventPlayerDeath e, GameEventInfo info)
    {
        if (_phase is not (Phase.Replay or Phase.Fight) || e.Userid == null) return HookResult.Continue;
        if (_d.IsMe(e.Userid)) EndRep(Lost());
        else if (_d.IsMe(e.Attacker)) EndRep("won", e.Headshot);
        else Restart(skip: false);  // he fell or the world killed him: no result, again
        return HookResult.Continue;
    }

    void EndRep(string result, bool headshot = false)
    {
        if (_progress == null || Current is not { } s) return;
        var won = result == "won";
        if (won && Moving) result = WonMoving;  // a win opened on the move (PeekReplay.Stop.cs)
        else if (won && Exposed) result = WonExposed;  // PeekReplay.Expose.cs
        var afk = result == Afk;  // no try of the spot: the same spot again, once he is back
        _d.Trace($"rep end: {result}");
        _firstHead ??= won ? headshot : null;  // a one-shot kill logs its hurt first; this is a fallback
        result = Burst(result, _firstHead == true || _oneShot);  // PeekReplay.Burst.cs
        HideHint();
        var counted = !afk && _progress.Record(won, (_firstHead == true || _oneShot) && !Moving && !Swapped && !Exposed && NadeClean, _hint, result == "timeout_unseen", Loss(result));  // head first or one shot, no move/hint
        if (afk && _d.Test) _testAway = 1;
        TestMoved(won);  // PeekReplay.Stop.cs
        if (_d.Test && won && !counted && _firstHead == false) _testBodyWin = true;
        var (aways, awayS) = Aways();
        _d.Row(new Dictionary<string, object?>
        {
            ["spot"] = _progress.Current + 1, ["lap"] = _progress.Lap,
            ["label"] = s.Label, ["result"] = result, ["won"] = won, ["head_first"] = _firstHead, ["one_shot"] = _oneShot, ["counted"] = counted, ["my_hits"] = _myHits,
            ["shots"] = _shots, ["engage"] = _engageReason, ["secs"] = Math.Round(Server.CurrentTime - _repStart, 2),
            ["weapon"] = s.Me.Weapon, ["killer_weapon"] = s.Killer.Weapon, ["away"] = aways, ["away_s"] = awayS,
            ["hp"] = _hp, ["armor"] = _armor, ["hint"] = _hint, ["run"] = _progress.Run,
        }.Concat(StopRow(s)).Concat(SightRow()).Concat(SprayRow()).Concat(LeashRow()).Concat(TimingRow()).Concat(DuelRow(_d.Bot())).Concat(GunRow()).Concat(ExposeRow(result)).Concat(MissRow()).Concat(_idleRow).ToDictionary(x => x.Key, x => x.Value));
        _d.Flash(Told(result, _firstHead, _oneShot) + EndText(result) + DuelText(result) + StopText() + (afk ? "" : HintText()), 2.5f);
        Server.ExecuteCommand("bot_stop 1");
        var cleared = _progress.Cleared(_progress.Current);
        if (TestCovered(_progress.Lap, _progress.Current) || _d.TimeUp())
        {
            Finish("timeup");
            return;
        }
        if (!afk && !_progress.Next())
        {
            if (_progress.Lap == 1 && _d.Session?.MoreMaps == true)
            {
                _d.Flash("All cleared: on to another map's duels", 6f);
                Finish("complete");  // the coach starts the next map (coach.refill)
                return;
            }
            _d.Flash(_progress.NewLap(), 4f);  // no other map left: the time is his, laps until time up
        }
        else if (cleared) _d.Flash($"Spot cleared: {s.Label}", 2.5f);
        _phase = Phase.Pause;
        Later(PauseS);
    }
}
