// StrafeFlow: counter-strafing as pure movement, no shooting, no bots (kuhy, 2026-12-17: "make a VERY
// MINIMALISTIC just moving A/D drill ... JUST MOVEMENT NO SHOOTING, or 'flow of counter strafe' to see
// how long I can keep it up"). He stands where he spawns with a rifle. The HUD says A or D: hold it.
// Then STOP: stop dead by tapping the other key (a counter-strafe). A stop is clean when he is under
// the gun's accurate speed (coach.strafedrill.limit) within StopS of his counter-key press (letting
// go of the key takes about 0.24 s, a counter-strafe about 0.1 s; his reaction to STOP is not in it,
// StrafeFlow.Keys.cs) and still under it HoldS later (no drift back).
// The cue always sends him back toward where he started, so he never strafes into a wall.
//
// One JSON line per stop in csgo/strafeflow/results.jsonl (coach.strafeflow scores it): the streak
// of clean stops in a row is his flow. Self-test: the CT bot is moved by velocity, 0.25 s after STOP
// it taps the counter key and stops dead, or every third stop it just lets go (let_go).
//
// Straight into reps (review 1797520644: ~8 s standing after the spawn before a cue could come): the
// reps begin as soon as he is on CT and alive in a live round (his team change, his spawn), not on
// DrillCore's fixed timer after the join, and the first cue comes FirstCueS after the opening flash.
// No shooting: an empty rifle, no knife, a row per attack press (StrafeFlow.NoShot.cs).
// The AK only: off it, he is put back on it and the cue running then is not judged (StrafeFlow.Weapon.cs).
// By stops, not minutes (review 1797520644): the session is its Stops synced stops (coach: 40), then
// complete; its minutes are only a cap, and that clock (clock.json) starts at his first cue.
// Harder once he's consistent (review 1797520644): levels normal, fast, chain (StrafeFlow.Level.cs).
// Sound cues as well as text, the last stop's ms in color, a trend at the end (StrafeFlow.Cues.cs).
// Two paces: "cue" (the above, reaction work) and "self", no cues: his own A-D, each stop judged
// from his counter tap, the streak alone in big text (review 1797522918, StrafeFlow.Self.cs).
// The cue alone in big color text, the stats small; the strafe axis locked at Begin (StrafeFlow.Axis.cs).
using System.Text.Json.Serialization;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace StrafeFlow;

public sealed partial class Session : DrillSession
{
    [JsonPropertyName("weapon")] public string Weapon { get; set; } = "weapon_ak47";
    [JsonPropertyName("limit")] public float Limit { get; set; } = 73.1f;  // accurate under this (u/s)
    [JsonPropertyName("top")] public float Top { get; set; } = 215f;       // the gun's run speed
    [JsonPropertyName("stops")] public int Stops { get; set; }             // complete after this many (0: on time)
    [JsonPropertyName("level")] public int Level { get; set; }             // the level he starts on (his last)
    [JsonPropertyName("bests")] public int[] Bests { get; set; } = new int[3];  // his all-time best streak per level
    [JsonPropertyName("up")] public int Up { get; set; } = 20;             // a level up: his last Up stops >= 80 % clean
    [JsonPropertyName("pace")] public string Pace { get; set; } = "cue";   // "cue" or "self" (StrafeFlow.Self.cs)
    [JsonPropertyName("self_after")] public int SelfAfter { get; set; }    // self-test: self pace after this many stops
}

public sealed partial class Saved
{
    public int Stops { get; set; }
    public int Clean { get; set; }
    public int Streak { get; set; }
    public int Best { get; set; }
    public int Shots { get; set; }  // attack presses (no shooting: each is a "shot" row)
    public int Level { get; set; }
    public int[] Bests { get; set; } = new int[3];  // best streak per level, all-time
    public List<bool> Window { get; set; } = new();  // his last stops at this level: clean?
    public List<int?> Ms { get; set; } = new();  // each stop's ms to stop (null: never under), the end's trend
    public int Missed { get; set; }  // cues he never reached speed on (no_move rows, StrafeFlow.Miss.cs)
    public int Again { get; set; }  // a missed cue's way (+1 D, -1 A) until its stop is judged, kept over a hot reload
    public int Off { get; set; }  // cues cut: he was off the gun (wrong_weapon rows, StrafeFlow.Weapon.cs)
    public int Short { get; set; }  // self pace: runs under speed, not judged (StrafeFlow.Self.cs)
    public int Synced { get; set; }  // stops from a run at speed: the session's count (StrafeFlow.Sync.cs)
}

public sealed partial class StrafeFlow : BasePlugin
{
    public override string ModuleName => "StrafeFlow";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Counter-strafe flow: A-D and stop dead on the cue, no shooting";

    // under the limit the level's StopS after STOP: a counter-strafe (normal 0.15 s, Level.cs)
    const float HoldS = 0.25f;   // and still under it this long after
    const float LateS = 1.0f;    // not under it by then: late
    const float AtSpeed = 0.8f;  // his run's hold starts at this share of the gun's run speed; under it at STOP: early
    const float FirstCueS = 1f;  // the first cue this long after Begin (it was 2 s)

    enum Phase { Idle, Rest, Move, Stop, Done }

    Drill<Session> _d = null!;
    readonly Random _rng = new();
    Phase _phase = Phase.Idle;
    Saved _n = new();
    float _nextAt, _stopAt, _cueSpeed, _peak;
    float? _underAt;
    int _dir = 1;  // +1: D (right), -1: A (left)
    bool _centered, _pending;
    int _spawns, _begun = -1;  // his spawns seen; the spawn the running reps were begun on
    string _last = "";

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[] { "bot_kick", "bot_quota 0", "bot_quota_mode normal", "bot_chatter off", "bot_stop 1" },
            TestBots = new[] { "bot_add_ct" },
            NoSession = "StrafeFlow: no flow session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _n = Standing(_d.Kept<Saved>());
                _phase = Phase.Idle;
                _centered = false;
                // Loaded with a session: the coach knows the drill runs (coach.pluginready; none: it warns him)
                _d.Row(new Dictionary<string, object?> { ["event"] = "ready" });
            },
            State = () => _n,
            Begin = Begin,
            HudBody = HudBody,
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterEventHandler<EventPlayerSpawn>(OnSpawn);
        RegisterEventHandler<EventPlayerTeam>(OnTeam);
        _d.Load(hotReload);
    }

    public override void Unload(bool hotReload)
    {
        Marks.Clear();  // the colored ms sign: Marks.cs
        ScreenText.Clear();  // self pace's streak
    }

    /// <summary>He spawned: begin now if the round is live (else DrillCore's Go waits for it).</summary>
    HookResult OnSpawn(EventPlayerSpawn e, GameEventInfo info)
    {
        if (!_d.IsMe(e.Userid)) return HookResult.Continue;
        _spawns++;
        AddTimer(0.1f, () => Soon("spawn"), TimerFlags.STOP_ON_MAPCHANGE);  // a frame for the spawn to finish
        return HookResult.Continue;
    }

    /// <summary>DrillCore moved him to CT: spawn him now (Begin respawns him), not 2.5 s after the join.</summary>
    HookResult OnTeam(EventPlayerTeam e, GameEventInfo info)
    {
        if (e.Team == (int)CsTeam.CounterTerrorist && _d.IsMe(e.Userid)) AddTimer(0.1f, () => Soon("team change"), TimerFlags.STOP_ON_MAPCHANGE);
        return HookResult.Continue;
    }

    void Soon(string why)
    {
        if (_d.Session == null || (_begun == _spawns && _phase != Phase.Idle) || !Live()) return;
        if (_d.Me() is not { Team: CsTeam.CounterTerrorist or CsTeam.Terrorist }) return;  // still picking a team
        _d.Trace($"begin on his {why}");
        Begin();
    }

    static bool Live() => Utilities.FindAllEntitiesByDesignerName<CCSGameRulesProxy>("cs_gamerules")
        .FirstOrDefault()?.GameRules is { FreezePeriod: false, WarmupPeriod: false };

    void Begin()
    {
        _pending = false;
        if (_phase == Phase.Done || _d.Session is not { } s) return;
        if (_d.Me() is not { } me) { Later(); return; }
        if (!me.PawnIsAlive) { me.Respawn(); Later(); return; }
        if (_phase != Phase.Idle && _begun == _spawns) return;  // already begun on this spawn (OnSpawn, then Go)
        _begun = _spawns;
        _reArmAt = Server.CurrentTime + 0.3f;  // the equip's own `use` first (StrafeFlow.Weapon.cs)
        Game.Equip(me, Game.Fragile(new Side { Weapon = s.Weapon }));
        AddTimer(0.1f, () =>
        {
            if (!me.IsValid) return;
            me.ExecuteClientCommandFromServer($"use {s.Weapon}");
            Dry(me);  // a frame after the equip: the given guns are set up by then
        });
        if (!_centered) Center(me);  // the start and its axis, once (StrafeFlow.Axis.cs)
        Say(Self(s) ? Intro(s) : "PART 1: MOVE ONLY, no shooting. Hold the key shown; on STOP, tap the other key to stop dead.", 3f, Server.CurrentTime);
        _d.Trace($"begin: me {me.PlayerName}, {_n.Stops} stops so far");
        _judgedAt = null;  // the first cue has no gap
        Rest(Server.CurrentTime + FirstCueS);
    }

    void Later()
    {
        if (_pending) return;
        _pending = true;
        AddTimer(1f, Begin, TimerFlags.STOP_ON_MAPCHANGE);
    }

    void Rest(float until)
    {
        _phase = Phase.Rest;
        _nextAt = until;
    }

    void OnTick()
    {
        if (_phase is Phase.Idle or Phase.Done || _d.Session is not { } s) return;
        if (_d.TimeUp()) { Finish("timeup"); return; }
        if (_d.Me() is not { } me || me.PlayerPawn.Value is not { AbsOrigin: not null } pawn) return;
        var now = Server.CurrentTime;
        Game.SideOnly(me);  // A-D only: W/S does nothing here
        Shots(me);
        if (!OnGun(me, s, now)) return;  // off the gun: back on it, the cue running then not judged
        var v = Game.Speed(me);
        if (_d.Test) TestMove(pawn, s, now);
        Axis(pawn, s, now);  // his view off the locked axis
        if (Self(s)) { SelfTick(me, s, now, v); return; }  // his own pace, no cues
        Watch(me, now);  // his A/D: the counter press after STOP
        switch (_phase)
        {
            case Phase.Rest when now >= _nextAt:
                Cue(pawn, now);
                break;
            case Phase.Move:
                _peak = MathF.Max(_peak, v);
                Running(s, now, v);
                if (now < _stopAt) break;
                if (!_atSpeed) { Missed(now); break; }  // never at speed: the cue again
                _phase = Phase.Stop;
                _cueSpeed = v;
                _underAt = null;
                Armed();
                Cued(true, now);
                break;
            case Phase.Stop:
                if (_underAt == null && v <= s.Limit) _underAt = now;
                if (_underAt is { } u)
                {
                    if (v > s.Limit) Judge(s, now, "overshoot", u - _stopAt);
                    else if (now - u >= HoldS) Judge(s, now, Stopped(s, u), u - _stopAt);
                }
                else if (now - _stopAt > LateS) Judge(s, now, "late", null);
                break;
        }
        BigCue(me);  // the cue alone, big, in color
    }

    void Judge(Session s, float now, string result, float? stopS)
    {
        var clean = result == "clean";
        var self = Self(s);  // before this stop counts: the self-test's switch comes after it
        _n.Again = 0;  // a missed cue, run and judged (StrafeFlow.Miss.cs)
        _n.Stops++;
        if (clean) _n.Clean++;
        _n.Streak = clean ? _n.Streak + 1 : 0;
        _n.Best = Math.Max(_n.Best, _n.Streak);
        var lv = _n.Level;
        if (!self) _n.Bests[lv] = Math.Max(_n.Bests[lv], _n.Streak);
        var ms = stopS is { } t ? (int?)Math.Round(t * 1000) : null;
        _n.Ms.Add(ms);
        Timed();
        if (!self) Sign(result, result == "let_go" ? null : _decelMs ?? ms);
        var me = _d.Me();
        _last = self ? Gapped(result, ms, now) : Said(result, ms);  // his own pace: the gap to the tap (StrafeFlow.Gap.cs)
        var row = new Dictionary<string, object?>
        {
            ["stop"] = _n.Stops, ["dir"] = _dir > 0 ? "D" : "A", ["result"] = result, ["clean"] = clean,
            ["stop_ms"] = ms, ["cue_speed"] = Math.Round(_cueSpeed), ["peak"] = Math.Round(_peak),
            ["limit"] = s.Limit, ["streak"] = _n.Streak, ["best"] = _n.Best,
            ["shots"] = _n.Shots, ["dry"] = me != null && Ammo(me) == 0,
            ["level"] = lv, ["name"] = L.Name, ["level_best"] = _n.Bests[lv], ["gap_ms"] = _gapMs,
            ["sounds"] = _sounds, ["weapon"] = Held(me),
        };
        KeyRow(row);
        AxisRow(row, self);
        SelfRow(row, self);
        SyncRow(s, row);
        PromptRow(row, result, self);
        _d.Row(row);
        if (!self) Track(s, clean);  // his last stops at this level: up a level?
        _judgedAt = now;
        if (AllIn(s)) { Finish("complete"); return; }
        if (Self(s)) Free(now);  // his own pace: the next run is his
        else Rest(now + L.RestS);
    }

    void Finish(string why)
    {
        if (_phase == Phase.Done) return;
        _phase = Phase.Done;
        ScreenText.Clear();  // the end screen in the center text
        _d.Row(LeadNext(AimEnd(new Dictionary<string, object?> { ["event"] = why, ["stops"] = _n.Stops, ["synced"] = _n.Synced, ["clean"] = _n.Clean, ["best"] = _n.Best, ["missed"] = _n.Missed, ["off_weapon"] = _n.Off, ["trend_ms"] = Trend(), ["gap_trend_ms"] = Medians(_n.Gaps) })));
    }

    string HudBody()
    {
        if (_d.Session is not { } s) return "";
        if (Self(s) && _phase != Phase.Done) return Result(s);  // self: the streak big, its last stop in one line
        var cue = _phase switch  // the cue itself is big, alone (BigCue)
        {
            Phase.Move or Phase.Stop => "",
            Phase.Done => "Session over" + NextSaid() + TrendLine(),
            _ => _last,
        };
        var pct = _n.Stops > 0 ? $" ({100 * _n.Clean / _n.Stops} %)" : "";
        var missed = (_n.Missed > 0 ? $" · cue missed {_n.Missed}" : "") + (_n.Off > 0 ? $" · off the gun {_n.Off}" : "");
        var left = s.Stops > 0 ? $"{Math.Max(0, s.Stops - _n.Synced)} stops · " : "";
        return $"{cue}{(cue == "" ? "" : "\n")}Flow {_n.Streak} · {L.Title} best {_n.Bests[_n.Level]} · clean {_n.Clean}/{_n.Stops}{pct}{missed}\n{left}{DrillKit.Clock(_d.SecondsLeft())} left{Still()}";
    }
}
