// TradeDrill: a mate goes down next to you, trade him, on a local dedicated server.
//
// The coach writes csgo/tradedrill/session.json (map, spots, trades needed, minutes) from the
// trade chances of his matches (coach.trades: a mate died near him while he was alive). Each rep:
// you stand where you stood, with your gun at 1 HP, no armor (Game.Fragile); a CT bot (your mate)
// stands where he fell; the killer, an expert T bot with his gun, waits out of sight. After a
// random 1-2.5 s the killer stands where he stood when he shot him, looking where he looked, the
// mate drops as his kill ("TRADE!", the killfeed shows the killer's gun), and after his reaction
// time the killer fights for real. The rep ends when you kill him (traded), he kills you (lost; lost_hit: Follow.cs) or
// TradeS pass (missed_unseen|missed_noshot|missed_late, Late.cs). A spot he keeps missing shows where the
// killer will be (Hint.cs). Each spot starts slow, the killer holding 1 s after the cue; a trade brings
// full speed (his react_s), 3 non-trades in a row there slow again; only full-speed trades clear (Model.cs Progress); near to far, Model.Band.cs. A miss serves its spot again at once, up to
// 3 tries in a row ("again 2/3", Model.cs Progress.Next); a trade or the 3rd try moves on to the next spot. A spot is
// cleared after N trades; then laps of weak and parked spots (Model.Lap.cs, .Park.cs) till time's up. The knife out is no trade (Knife.cs),
// nor a kill opened by a shot on the move (traded_moving, Stop.cs); his killer dead by another hand: void (Void.cs).
// Wait: his input (Ready.cs), the leash (Leash.cs).
//
// Every rep is one JSON line in csgo/tradedrill/results.jsonl; coach.tradedrill scores it.
// F6 (css_trade_again) restarts the current rep, F7 (css_trade_next) skips the spot.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill : BasePlugin
{
    public override string ModuleName => "TradeDrill";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "A mate goes down next to you: trade his killer";

    const float PauseS = 2.5f;              // between reps: the result stays on screen
    const float CueMinS = 1f, CueMaxS = 2.5f;
    const float AddEveryS = 3f;             // a missing bot is added again only after this
    const float PlacedU = 50f;              // the killer this close to his spot at the cue: placed

    enum Phase { Idle, Wait, Live, Pause, Done }

    Drill<Session> _d = null!;
    Progress? _progress;
    Phase _phase = Phase.Idle;
    float _repStart, _cueAt, _addedAt = -100f;
    float? _cueT;
    int _myHits;
    bool _pendingStart, _placed;
    readonly Random _rng = new();

    public override void Unload(bool hotReload) => Marks.Clear();

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = BotCommands,
            TestBots = new[] { "bot_add_ct", "bot_add_ct", "bot_add_t" },  // me, the mate, the killer
            NoSession = "TradeDrill: no trade session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _progress = _d.Session == null ? null : new Progress(_d.Session.Spots.Count, _d.Session.WinsNeeded,
                    _d.Session.Spots.Select(x => x.Band).ToArray(), _d.Session.Bands.ToArray(), _d.Session.StartSpot - 1,
                    _d.Session.LapWins, _d.Session.LapPct, _d.Session.ParkReps);
                if (_progress != null && _d.Kept<Progress.Saved>() is { } k) _progress.Load(k);
                _phase = Phase.Idle;
                ReadyRow();  // the build that runs (Build.cs)
            },
            State = () => _progress?.Save(),
            Begin = StartRep,
            HudBody = HudBody,
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterEventHandler<EventPlayerHurt>(OnHurt);
        RegisterEventHandler<EventPlayerDeath>(OnDeath);
        LoadDeath();
        LoadLate();
        LoadTest();
        LoadReady(hotReload);
        AddCommand("css_trade_again", "TradeDrill: this rep again", (p, _) => Restart(skip: false));
        AddCommand("css_trade_next", "TradeDrill: next spot", (p, _) => Restart(skip: true));
        _d.Load(hotReload);
    }

    // ---- setup: two bots (the mate on CT, the killer on T) added per rep when missing, frozen until the cue
    static readonly string[] BotCommands =
        { "bot_quota_mode normal", "bot_difficulty 3", "bot_kick", "bot_chatter off", "bot_quota 0", "bot_stop 1" };

    Spot? Current => _d.Session is { } s && _progress != null && _progress.Count > 0 ? s.Spots[_progress.Current] : null;

    static IEnumerable<CCSPlayerController> Bots(CsTeam team) =>
        Utilities.GetPlayers().Where(p => p.IsValid && p.IsBot && !p.IsHLTV && p.Team == team);

    /// <summary>The CT bot who is not me (in the self-test, a CT bot plays me).</summary>
    CCSPlayerController? Mate() => Bots(CsTeam.CounterTerrorist).FirstOrDefault(p => !_d.IsMe(p));

    CCSPlayerController? Killer() => Bots(CsTeam.Terrorist).FirstOrDefault();

    bool IsKiller(CCSPlayerController? p) => p != null && Killer() is { } k && p.Index == k.Index;

    bool IsMate(CCSPlayerController? p) => p != null && Mate() is { } m && p.Index == m.Index;

    // ---- a rep

    void StartRep()
    {
        _pendingStart = false;
        if (_phase == Phase.Done || Current is not { } s) return;
        var me = _d.Me();
        if (me == null) return;  // starts when the player is in (OnConnect)
        var (mate, killer) = (Mate(), Killer());
        _d.Trace($"start rep: phase {_phase}, me {me.PlayerName}/{me.Team}, mate {mate?.PlayerName}, killer {killer?.PlayerName}");
        if (mate == null || killer == null)
        {
            if (!_d.Test && Server.CurrentTime - _addedAt > AddEveryS)
            {
                _addedAt = Server.CurrentTime;
                if (mate == null) Server.ExecuteCommand("bot_add_ct");
                if (killer == null) Server.ExecuteCommand("bot_add_t");
            }
            Later(1f);
            return;
        }
        if (me.Team != CsTeam.CounterTerrorist) me.ChangeTeam(CsTeam.CounterTerrorist);
        Server.ExecuteCommand("bot_stop 1");
        if (!me.PawnIsAlive || !mate.PawnIsAlive || !killer.PawnIsAlive)
        {
            foreach (var p in new[] { me, mate, killer }.Where(p => !p.PawnIsAlive)) p.Respawn();
            Later(0.3f);
            return;
        }
        Game.Equip(me, Game.Fragile(s.Me));
        TestKnife(me);
        Game.Place(me, s.Me);
        Game.Equip(mate, s.Mate);
        Game.Place(mate, s.Mate);
        Game.Freeze(mate, true);
        Game.Equip(killer, s.Killer);
        Hide(killer);
        Arm(Server.CurrentTime);  // Ready.cs: the rep's clock, or the first one waits for him
        _cueT = null;
        _myHits = 0;
        ResetLate();
        ResetKnife();
        ResetStop();
        _placed = false;
        _mateKill = false;
        _mateFeed = null;
        _d.Started ??= DrillKit.Now();
        _phase = Phase.Wait;
        Hint(s);  // Hint.cs: where the killer will be, on a hinted rep
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Me.Weapon}"); });
    }

    /// <summary>The killer out of sight until the cue: on a T spawn, held still.</summary>
    static void Hide(CCSPlayerController killer)
    {
        var spawn = Utilities.FindAllEntitiesByDesignerName<CBaseEntity>("info_player_terrorist").FirstOrDefault()?.AbsOrigin;
        if (spawn != null && killer.PlayerPawn.Value is { } pawn)
            pawn.Teleport(new System.Numerics.Vector3(spawn.X, spawn.Y, spawn.Z), null, System.Numerics.Vector3.Zero);
        Game.Freeze(killer, true);
    }

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartRep, TimerFlags.STOP_ON_MAPCHANGE);
    }

    void OnTick()
    {
        var now = Server.CurrentTime;
        if (_phase is Phase.Wait or Phase.Live && Current is { } cur)
        {
            NoKnife(cur, now);  // Knife.cs
            SampleStop(cur, now);  // Stop.cs
        }
        if (_phase == Phase.Wait) WaitInput(now);
        if (_phase == Phase.Wait && now >= _cueAt && !_waiting) Cue();
        else if (_phase == Phase.Live && _cueT is { } t && _d.Session is { } ses && now - t > ses.TradeS) EndRep(Missed());
        else if (_phase == Phase.Live) Watch();  // Late.cs
    }

    /// <summary>The killer stands where he stood and the mate drops as his kill (Death.cs);
    /// the killer fights after his reaction time.</summary>
    void Cue()
    {
        if (Current is not { } s || Mate() is not { } mate || Killer() is not { } killer)
        {
            Restart(skip: false);
            return;
        }
        HideHint(cue: true);
        Game.Freeze(killer, false);
        Game.Place(killer, s.Killer);
        NotePlace();
        Game.Freeze(mate, false);
        KillMate(mate);
        var o = killer.PlayerPawn.Value?.AbsOrigin;
        _placed = o != null && s.Killer.Pos is { Length: 3 } p
            && MathF.Sqrt((o.X - p[0]) * (o.X - p[0]) + (o.Y - p[1]) * (o.Y - p[1])) < PlacedU;
        _cueT = Server.CurrentTime;
        _phase = Phase.Live;
        _d.Flash("TRADE!" + CueNote(s, killer), 1.5f);
        _d.Trace($"cue: killer placed {_placed}");
        var staged = TestMiss();  // Test.cs: the bots stay stopped, a sure miss
        TestVoid(killer);  // Void.cs
        AddTimer(_progress!.ReactS(s.ReactS), () => { if (_phase != Phase.Live || staged) return; _fight = true; Server.ExecuteCommand("bot_stop 0"); }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        if (_phase == Phase.Live && _d.IsMe(e.Attacker) && IsKiller(e.Userid))
        {
            _myHits++;
            _dmgDealt += e.DmgHealth;
            NoteHit(e.Health);  // Follow.cs
        }
        return HookResult.Continue;
    }

    HookResult OnDeath(EventPlayerDeath e, GameEventInfo info)
    {
        if (IsMate(e.Userid)) _mateFeed = IsKiller(e.Attacker) ? e.Weapon : "suicide";  // as the killfeed shows it
        if (LateKill(e)) return HookResult.Continue;  // after a miss: logged, not a trade
        if (KillerDied(e)) return HookResult.Continue;  // Void.cs
        if (_phase is not (Phase.Wait or Phase.Live) || e.Userid == null || IsMate(e.Userid)) return HookResult.Continue;
        if (_phase == Phase.Live && _d.IsMe(e.Userid)) EndRep(Lost());
        else if (_phase == Phase.Live && IsKiller(e.Userid) && _d.IsMe(e.Attacker)) EndRep("traded");
        else Restart(skip: false);  // a fall, the world, a death before the cue: no result, again
        return HookResult.Continue;
    }

    void EndRep(string result)
    {
        if (_progress == null || Current is not { } s) return;
        result = Voided(result);
        if (_knifed && result == "traded") result = "knifed";  // the knife out: no trade
        result = Moved(result);  // a shot on the move: no trade
        var traded = result == "traded";
        _d.Trace($"rep end: {result}");
        HideHint();
        var (stage, open) = (_progress.StageNow, _progress.Open);
        if (result != Void) _progress.Record(traded, result, _sawS);
        _d.Row(LateFields(result).Concat(new Dictionary<string, object?>
        {
            ["spot"] = _progress.Current + 1, ["lap"] = _progress.Lap, ["label"] = s.Label, ["result"] = result, ["traded"] = traded, ["run"] = _progress.Run, ["stage"] = stage, ["band"] = s.Band, ["open"] = open, ["knifed"] = _knifed,
            ["secs"] = _cueT is { } t ? Math.Round(Server.CurrentTime - t, 2) : null,
            ["cue_s"] = Math.Round(_cueAt - _repStart, 2), ["ready_s"] = _readyS, ["my_hits"] = _myHits, ["killer_placed"] = _placed,
            ["mate_feed"] = _mateFeed, ["hint"] = _hint, ["killer_place"] = _progress.Places[_progress.Current],
            ["match"] = s.Outcome, ["weapon"] = s.Me.Weapon, ["killer_weapon"] = s.Killer.Weapon,
        }).Concat(StopRow(s)).Concat(VoidRow(result)).Concat(LeashRow()).ToDictionary(kv => kv.Key, kv => kv.Value));
        _d.Flash(result == Void ? VoidText() : result switch
        {
            "traded" => "TRADED", "lost" => "LOST", LostHit => FollowText(), "missed_unseen" => "Too slow: never saw him",
            "missed_noshot" => "Too slow: saw him, no shot",
            "knifed" => "KNIFED: not a trade, keep your gun out", TradedMoving => MovingText(), _ => "Too slow: no trade",
        } + (result == LostHit ? "" : StopText()) + HintText() + StageText() + _progress.OpenedText + _progress.ParkText(s.Label), 2.5f);
        Server.ExecuteCommand("bot_stop 1");
        TestLate();
        var cleared = _progress.Cleared(_progress.Current);
        if (_d.TimeUp() || TestCovered())
        {
            Finish("timeup");
            return;
        }
        if (result != Void)  // void: the same spot and try again
        {
            if (!_progress.Next()) _d.Flash(_progress.NewLap(), 4f);  // never "complete": the block's time is his
            else if (cleared) _d.Flash($"Spot cleared: {s.Label}", 2.5f);
        }
        _phase = Phase.Pause;
        Later(PauseS);
    }

    /// <summary>The flash's word on a stage change (Model.cs Progress.Moved).</summary>
    string StageText() => _progress!.Moved switch
    {
        > 0 => "\nUp: full speed next, the killer fights at once",
        < 0 => $"\n{Progress.Down} in a row: the killer waits {Progress.SlowReactS:0.#} s again",
        _ => "",
    };

    void Restart(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _progress == null) return;
        Server.ExecuteCommand("bot_stop 1");
        HideHint();
        if (skip && !_progress.Next(skip: true)) return;
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        if (_progress == null) return;
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["lap"] = _progress.Lap, ["cleared"] = _progress.ClearedCount, ["spots"] = _progress.Count });
    }

    string HudBody()
    {
        if (_progress == null || _progress.Count == 0) return "TradeDrill: no trade chances on this map yet";
        if (_phase == Phase.Done) return $"Time's up: {_progress.ClearedCount}/{_progress.Count} spots cleared, lap {_progress.Lap}";
        var hint = _phase != Phase.Wait ? "" : _waiting && _inputAt == null ? "\nReady: move to start" : "\nYour mate is about to go down: trade him" + (_hint ? "\n" + Hud(Current!) : "");
        return _progress.Line(Current!.Label) + hint + "\n" + _progress.Footer(_d.SecondsLeft());
    }
}
