// TradeDrill: trade your mate, on a local server.
//
// coach.trades writes csgo/tradedrill/session.json (map, spots, trades needed, minutes) from his matches' trade
// chances. Each rep: you stand where you stood, your gun at 1 HP, no armor (Game.Fragile); a CT bot
// (your mate) stands where he fell; the killer, an expert T bot with his gun, waits out of sight. After a random
// 1-2.5 s the killer stands where he stood, looking where he looked, the mate drops as his kill ("TRADE!"), and
// after his reaction time the killer fights for real. The rep ends when you kill him (traded), he kills you (lost;
// lost_hit: Follow.cs) or TradeS pass (missed_unseen|missed_noshot|missed_late, Late.cs; no_swing|blind_fire,
// Sight.cs). A spot he keeps missing hints the killer (Hint.cs). Each spot starts slow, the killer
// holding 1 s after the cue; a trade brings full speed (his react_s), 3 non-trades in a row there slow again; only
// full-speed trades clear (Model.cs Progress); near to far, Model.Band.cs. A miss serves its spot again at once, up
// to 3 tries ("again 2/3", Progress.Next); a trade or the 3rd try moves on; a slow kill on a mastered
// spot repeats it too (Master.cs). A spot is cleared after N trades; then
// laps of weak and parked spots (Model.Lap.cs, .Park.cs) till time's up. The knife out is no trade (Knife.cs), nor
// a kill opened by a shot on the move (traded_moving, Stop.cs) or by held shots at range (traded_held, Tap.cs);
// his killer dead by another hand: void (Void.cs).
// Wait: Ready, Leash .cs.
//
// Each rep: one JSON line in csgo/tradedrill/results.jsonl (coach.tradedrill).
// F6 (css_trade_again): rep again; F7 (css_trade_next): skip the spot.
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

    const float CueMinS = 1f, CueMaxS = 2.5f;
    const float AddEveryS = 3f;             // a missing bot is added again only after this
    const float PlacedU = 50f;              // the killer this close to his spot at the cue: placed

    enum Phase { Idle, Wait, Live, Pause, Done, Afk }

    Drill<Session> _d = null!;
    Progress? _progress;
    Phase _phase = Phase.Idle;
    float _repStart, _cueAt, _addedAt = -100f;
    float? _cueT;
    int _myHits;
    bool _pendingStart, _placed;
    readonly Random _rng = new();

    public override void Unload(bool hotReload) { _d?.Unloaded(); Marks.Clear(); ScreenText.Clear(); }

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = BotCommands,
            TestBots = new[] { "bot_add_ct", "bot_add_ct", "bot_add_t" },  // me, the mate, the killer
            TestDelay = TestDelayS,  // TradeDrill.TestSpeed.cs
            NoSession = "TradeDrill: no trade session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _progress = _d.Session == null ? null : new Progress(_d.Session.Spots.Count, _d.Session.WinsNeeded,
                    _d.Session.Spots.Select(x => x.Band).ToArray(), _d.Session.Bands.ToArray(), _d.Session.StartSpot - 1,
                    _d.Session.LapWins, _d.Session.LapPct, _d.Session.ParkReps);
                _progress?.StartFast(_d.Session!.Spots);  // Model.Fast.cs
                if (_progress != null && _d.Kept<Progress.Saved>() is { } k) _progress.Load(k);
                _progress?.Regone(_d.Gone);
                _phase = Phase.Idle;
                ReadyRow();  // the build that runs (Build.cs)
            },
            State = () => _progress?.Save(), SkipSpot = SkipAt, OnSkip = DropSpot,
            Begin = StartRep,
            HudBody = HudBody, HudPhase = () => (int)_phase,
            BigHud = true,
            Closing = () => WonText,
            OneSentence = true,  // Big.cs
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
        if (me == null) { if (_d.Test) Later(0.5f); return; }  // once he is in; the test's bot: soon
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
        Game.Equip(me, Game.Fragile(Armed(s)));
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
        Aim();  // TradeDrill.Aim.cs: "Aim toward" on an off-target spot, after the hint
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {Gun(s)}"); });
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
        if (Away(now)) return;  // Afk.cs
        if (_phase is Phase.Wait or Phase.Live && Current is { } cur)
        {
            NoKnife(cur, now);  // Knife.cs
            SampleStop(cur, now);  // Stop.cs
        }
        if (_phase == Phase.Wait) WaitInput(now);
        if (_phase == Phase.Wait && now >= _cueAt && !_waiting) Cue();
        else if (_phase == Phase.Live && _cueT is { } t && _d.Session is { } ses && now - t > LiveS(ses)) EndRep(Missed());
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
        _hudCue = _d.Flash("TRADE!\n" + CueNote(s, killer), 1.5f);  // Big.cs: the note to his console
        _d.Trace($"cue: killer placed {_placed}");
        var staged = TestMiss();  // Test.cs: the bots stay stopped, a sure miss
        TestVoid(killer);  // Void.cs
        React(staged);  // Sight.cs
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        BurstHit(e);  // Shots.cs
        if (_phase == Phase.Live && _d.IsMe(e.Attacker) && IsKiller(e.Userid))
        {
            _myHits++;
            _dmgDealt += e.DmgHealth;
            NoteHit(e.Health, e.Hitgroup);  // Follow.cs
        }
        return HookResult.Continue;
    }

    HookResult OnDeath(EventPlayerDeath e, GameEventInfo info)
    {
        if (IsMate(e.Userid)) _mateFeed = IsKiller(e.Attacker) ? e.Weapon : "suicide";  // killfeed's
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
        result = Tapped(Sight(Moved(result)));  // a shot on the move, held shots (Tap.cs): no trade
        var traded = result == "traded";
        _d.Trace($"rep end: {result}");
        HideHint();
        var (stage, open) = (_progress.StageNow, _progress.Open);
        Judge(result);  // Master.cs: counted, slow or not
        _d.Row(LateFields(result).Concat(new Dictionary<string, object?>
        {
            ["spot"] = _progress.Current + 1, ["lap"] = _progress.Lap, ["label"] = s.Label, ["result"] = result, ["traded"] = traded, ["run"] = _progress.Run, ["stage"] = stage, ["band"] = s.Band, ["open"] = open, ["knifed"] = _knifed,
            ["secs"] = _cueT is { } t ? Math.Round(Server.CurrentTime - t, 2) : null,
            ["cue_s"] = Math.Round(_cueAt - _repStart, 2), ["ready_s"] = _readyS, ["my_hits"] = _myHits, ["killer_placed"] = _placed,
            ["mate_feed"] = _mateFeed, ["hint"] = _hint, ["killer_place"] = _progress.Places[_progress.Current],
            ["match"] = s.Outcome, ["weapon"] = Gun(s), ["killer_weapon"] = s.Killer.Weapon,
        }).Concat(StopRow(s)).Concat(VoidRow(result)).Concat(LeashRow()).Concat(GunRow()).Concat(AfkRow()).Concat(BigRow()).Concat(MasterRow()).Concat(_progress.FastRow(s, Counts(result))).ToDictionary(kv => kv.Key, kv => kv.Value));
        _d.Flash(result == Void ? VoidText() : result switch
        {
            _ when TapText(result) is { } tap => tap,
            "traded" => TradedText(), "lost" => "LOST", LostHit => FollowText(), "missed_unseen" => UnseenText(),
            "missed_noshot" => "Too slow: saw him, no shot",
            "knifed" => "KNIFED: keep your gun out", TradedMoving => MovingText(), _ => SightText(result),
        } + (result is LostHit or BlindFire ? "" : StopText()) + HintText() + StageText() + _progress.OpenedText + _progress.ParkText(s.Label), 2.5f);
        ConsoleLine(s);  // Big.cs
        Server.ExecuteCommand("bot_stop 1");
        TestLate();
        var cleared = _progress.Cleared(_progress.Current) && AgainS(result) == null;  // "Again" stays up
        if (_d.TimeUp() || TestCovered())
        {
            Finish("timeup");
            return;
        }
        if (Moves(result))  // void, a scaffold rep (Scaffold.cs): the same spot
        {
            if (!_progress.Next()) _d.Flash(LapText(_progress.NewLap()), 4f);  // the time is his
            else if (cleared) _d.Flash($"Spot cleared: {s.Label}", 2.5f);
        }
        _phase = Phase.Pause;
        Later(WonStep());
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
        WonStep();
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["lap"] = _progress.Lap, ["cleared"] = _progress.ClearedCount, ["spots"] = _progress.Count });
    }
}
