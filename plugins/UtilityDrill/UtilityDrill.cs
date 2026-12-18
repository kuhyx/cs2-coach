// UtilityDrill: your match flashes, HEs and molotovs against the enemies who stood there, on a local server.
//
// The coach writes csgo/utilitydrill/session.json (coach.utildrill: map, spots, tries, laps).
// Each spot: you stand where you threw from in the match, facing where it burst, with that
// nade. Frozen T bots stand where the enemies stood when it burst, looking where they
// looked. You may move and throw from anywhere. The plugin sums what the nade did: the
// bots' blind seconds (player_blind) or the damage on them (player_hurt; a molotov's over
// its whole burn), minus the same on you; a flash that blinds you 0.5 s or more is wasted
// (Effect.SelfFail). The first throw at a spot counts; after a throw the next try shows the
// match target and how far off he was (UtilityDrill.Show.cs). F6 (css_util_again) re-places
// you, F7 (css_util_next) skips, F8 (css_util_show) his match angles. It runs until the clock: laps
// of the spots not cleared, wasted first throws first; one behind the match twice a lap (Gap.cs).
// A flash spot thrown useful 3 times in a row gets bots that react (React.cs).
//
// The throw is the projectile appearing (OnEntitySpawned). Self-test: the plugin spawns the
// projectile for the bot (UtilityDrill.Test.cs), the first throw of every other spot 20
// degrees off (not where the bots react).
//
// One JSON line per throw in csgo/utilitydrill/results.jsonl; coach.utildrill scores it.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace UtilityDrill;

public sealed partial class UtilityDrill : BasePlugin
{
    public override string ModuleName => "UtilityDrill";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Your match utility against the enemies who stood there";

    const float PauseS = 3f;
    const float FlyMaxS = 15f;      // no burst by then: nothing
    const float GoneS = 0.5f;       // the projectile went with no burst this long after
    const float SettleS = 0.3f;     // a flash or HE: its blinds and hurts come with the burst
    const float BurnS = 8f;         // a molotov: counted until its fire is out, at most this
    const float DriftU = 16f;       // a bot pushed further than this goes back to his spot

    enum Phase { Idle, Ready, Flying, Counting, Pause, Done }

    Drill<Session> _d = null!;
    Tally? _tally;
    Phase _phase = Phase.Idle;
    float _repStart, _thrownAt, _countUntil;
    float? _goneAt;
    CBaseCSGrenadeProjectile? _proj;
    Effect _fx = new();
    float[]? _land;
    Release? _release;
    bool _placed, _pendingStart;

    public override void Unload(bool hotReload) => Marks.Clear();

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[] { "bot_join_team T", "bot_quota_mode normal", "bot_difficulty 0", "bot_chatter off",
                                    "bot_stop 1", "sv_infinite_ammo 0", "ammo_grenade_limit_total 5" },
            TestBots = new[] { "bot_add_ct" },   // me; StartRep adds the T bots
            NoSession = "UtilityDrill: no utility session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _tally = _d.Session is { } s ? new Tally(s.Spots.Count, s.Tries, s.Spots) : null;
                if (_tally != null && _d.Kept<Tally.Saved>() is { } k) _tally.Load(k);
                _phase = Phase.Idle;
                _proj = null;
            },
            State = () => _tally?.Save(),
            Begin = StartRep,
            HudBody = HudBody,
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterListener<Listeners.OnEntitySpawned>(OnSpawned);
        RegisterListener<Listeners.OnEntityDeleted>(ent =>
        {
            if (_proj != null && ent.Handle == _proj.Handle)
            {
                _proj = null;
                _goneAt ??= Server.CurrentTime;
            }
        });
        RegisterEventHandler<EventFlashbangDetonate>((e, _) => Burst("flashbang", e.X, e.Y, e.Z));
        RegisterEventHandler<EventHegrenadeDetonate>((e, _) => Burst("hegrenade", e.X, e.Y, e.Z));
        RegisterListener<Listeners.OnEntitySpawned>(ent => Fires.OnSpawned(ent, (x, y, z) => Burst("molotov", x, y, z)));
        RegisterEventHandler<EventInfernoExpire>((e, _) =>
        {
            if (_phase == Phase.Counting && Current is { Fire: true }) _countUntil = Server.CurrentTime;
            return HookResult.Continue;
        });
        RegisterEventHandler<EventPlayerBlind>(OnBlind);
        RegisterEventHandler<EventPlayerHurt>(OnHurt);
        TestTraces();
        AddCommand("css_util_again", "UtilityDrill: this spot again", (p, _) => Restart(skip: false));
        AddCommand("css_util_next", "UtilityDrill: next spot", (p, _) => Restart(skip: true));
        AddCommand("css_util_show", "UtilityDrill: your match angles (this throw does not count)", (p, _) => ShowAngles());
        _d.Load(hotReload);
    }

    Spot? Current => _d.Session is { Spots.Count: > 0 } s && _tally != null ? s.Spots[_tally.Current] : null;

    /// <summary>The T bots that play the enemies (in the self-test a CT bot plays me).</summary>
    List<CCSPlayerController> Bots() =>
        Utilities.GetPlayers().Where(p => p.IsValid && p.IsBot && !p.IsHLTV && p.Team == CsTeam.Terrorist).ToList();

    // ---- a throw

    void StartRep()
    {
        _pendingStart = false;
        if (_phase == Phase.Done || Current is not { } s || _d.Session is not { } session) return;
        var me = _d.Me();
        var bots = Bots();
        _d.Trace($"start throw: spot {_tally!.Current + 1} try {_tally.Try + 1}, me {me?.PlayerName}/{me?.Team}, {bots.Count} bots");
        if (me == null) return;
        if (bots.Count < session.BotsNeeded)
        {
            Server.ExecuteCommand(_d.Test ? "bot_add_t" : $"bot_quota {session.BotsNeeded}");
            Later(1f);
            return;
        }
        if (me.Team != CsTeam.CounterTerrorist) me.ChangeTeam(CsTeam.CounterTerrorist);
        Server.ExecuteCommand("bot_stop 1");
        var used = bots.Take(s.Bots.Count).ToList();
        if (!me.PawnIsAlive || used.Any(b => !b.PawnIsAlive))
        {
            if (!me.PawnIsAlive) me.Respawn();
            foreach (var b in used.Where(b => !b.PawnIsAlive)) b.Respawn();
            Later(0.3f);
            return;
        }
        foreach (var b in bots.Skip(s.Bots.Count).Where(b => b.PawnIsAlive)) b.PlayerPawn.Value?.CommitSuicide(false, true);
        Game.Equip(me, s.Start);
        Game.Place(me, s.Start);
        ReactStart(s);
        for (var i = 0; i < used.Count; i++) PlaceBot(used[i], s.Bots[i], fresh: true, Want(s, i));
        _repStart = Server.CurrentTime;
        _proj = null;
        _goneAt = null;
        _fx = new Effect();
        _land = null;
        (_release, _eyesOff, _shown) = (null, 0f, false);
        if (_tally.Try == 0)
        {
            _target = false;   // a new spot: its target goes (Show.cs)
            Marks.Clear();
        }
        else if (!_target) DrawTarget(s, null);   // a retry after a hot reload: drawn again
        _d.Started ??= DrillKit.Now();
        _phase = Phase.Ready;
        _d.Flash((_react && _tally.Try == 0 ? "Bots react: they turn from a flash they see · " : "") + (_tally.Counts ? "First throw: this one counts · " : _tally.Try == 0 ? (_tally.Again ? "Behind your match: once more · " : $"Lap {_tally.Lap}, again · ")
                  : "Throw again: green = your match burst · ") + s.Goal, 2.5f);
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Weapon}"); });
        if (_d.Test) TestRep(s);
    }

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartRep, TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>His projectile appears: that is the throw (the self-test spawns its own).</summary>
    void OnSpawned(CEntityInstance ent)
    {
        if (_d.Test || _phase != Phase.Ready || !ent.DesignerName.EndsWith("_projectile")) return;
        var proj = new CBaseCSGrenadeProjectile(ent.Handle);
        Server.NextFrame(() =>
        {
            if (_phase != Phase.Ready || !proj.IsValid || !proj.DesignerName.EndsWith("_projectile")) return;
            var mine = _d.Me()?.PlayerPawn.Value is not { } pawn || !proj.Thrower.IsValid || proj.Thrower.Index == pawn.Index;
            if (mine) Thrown(proj);
        });
    }

    void Thrown(CBaseCSGrenadeProjectile proj)
    {
        _proj = proj;
        _thrownAt = Server.CurrentTime;
        _placed = Current is { } s && BotsInPlace(s);
        _release = Released(_d.Me()?.PlayerPawn.Value);
        _phase = Phase.Flying;
        _d.Trace($"thrown: {proj.DesignerName} after {_thrownAt - _repStart:0.0}s, bots in place {_placed}, {_release?.Line}");
    }

    HookResult Burst(string kind, float x, float y, float z)
    {
        if (_phase == Phase.Flying && Current is { } s && (s.Fire ? "molotov" : s.Nade) == kind)
        {
            if (_d.Test && kind == "molotov") FireTrace(s, x, y, z);
            _land = new[] { x, y, z };
            _eyesOff = EyesOff(s);
            _phase = Phase.Counting;
            _countUntil = Server.CurrentTime + (s.Fire ? BurnS : SettleS);
        }
        return HookResult.Continue;
    }

    bool Live => _phase is Phase.Flying or Phase.Counting;

    /// <summary>A bot of this spot or me: the effect counts (anyone else's is not this drill's).</summary>
    bool Counts(CCSPlayerController? victim, out bool onMe)
    {
        onMe = _d.IsMe(victim);
        return onMe || (victim != null && Bots().Any(b => b.Index == victim.Index));
    }

    HookResult OnBlind(EventPlayerBlind e, GameEventInfo info)
    {
        if (Live && Current is { Flash: true } && _d.IsMe(e.Attacker) && Counts(e.Userid, out var onMe))
            _fx.Add(onMe, e.BlindDuration);
        return HookResult.Continue;
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        if (!Live || Current is not { Flash: false } s || !_d.IsMe(e.Attacker) || !Counts(e.Userid, out var onMe)) return HookResult.Continue;
        var w = e.Weapon;
        if (s.Fire ? w is "inferno" or "molotov" or "incgrenade" : w == "hegrenade") _fx.Add(onMe, e.DmgHealth);
        return HookResult.Continue;
    }

    void OnTick()
    {
        if (_phase is Phase.Ready && _d.TimeUp())
        {
            Finish("timeup");
            return;
        }
        if (Current is not { } s) return;
        if (_phase is Phase.Ready or Phase.Flying or Phase.Counting) HoldBots(s);
        if (_phase == Phase.Flying) Watch(s);
        var now = Server.CurrentTime;
        if (_phase == Phase.Counting && now >= _countUntil) EndThrow("burst");
        else if (_phase == Phase.Flying && _goneAt is { } g && now - g >= GoneS) EndThrow("gone");
        else if (_phase == Phase.Flying && now - _thrownAt > FlyMaxS) EndThrow("timeout");
    }

    void EndThrow(string how)
    {
        if (_d.Session is not { } session || _tally == null || Current is not { } s) return;
        var first = _tally.Counts && !_shown;
        var miss = Miss.Of(s, _land);
        var useful = _fx.Useful(s);
        var selfFail = _fx.SelfFail(s);
        var streak = _shown ? _tally.Streak : useful ? _tally.Streak + 1 : 0;
        _d.Row(new Dictionary<string, object?>
        {
            ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["nade"] = s.Fire ? "molotov" : s.Nade, ["first"] = first,
            ["hit"] = Math.Round(_fx.Hit, 1), ["self"] = Math.Round(_fx.Self, 1), ["value"] = Math.Round(_fx.Value, 1),
            ["need"] = s.Need, ["useful"] = useful, ["self_fail"] = selfFail, ["result"] = useful ? "useful" : "wasted", ["how"] = how,
            ["match"] = s.Match, ["bots"] = s.Bots.Count, ["bots_placed"] = _placed, ["eyes_off"] = Math.Round(_eyesOff),
            ["land"] = _land?.Select(c => Math.Round(c, 1)).ToArray(), ["release"] = _release?.Row(), ["secs"] = Math.Round(_thrownAt - _repStart, 2),
            ["lap"] = _tally.Lap, ["streak"] = streak, ["cleared"] = streak >= Tally.ClearRun,
            ["try"] = _tally.Try + 1, ["shown"] = _shown, ["target"] = _target, ["land_off"] = miss?.Row(),
            ["again"] = _tally.Again, ["behind"] = _tally.BehindAfter(_fx.Hit, _shown), ["run"] = _tally.Run, ["react"] = ReactRow(),
        });
        _tally.Record(useful, s.Flash ? _fx.Self : 0f, _shown, _fx.Hit);
        _d.Trace($"throw end ({how}): hit {_fx.Hit:0.#}, self {_fx.Self:0.#}, {(useful ? "useful" : "wasted")}");
        _d.Flash((how == "burst" ? _fx.Line(s) : "NO BURST · " + _fx.Line(s)) + ReleaseHint() + (miss is { } m ? "\n" + m.Line : ""), PauseS);
        if (selfFail) _d.Me()?.PrintToChat($" {ChatColors.Red}SELF-FLASHED {_fx.Self:0.#} s{ChatColors.Default}: wasted, look away as it pops");
        _proj = null;
        if (_d.TimeUp() || _tally.Done(session.Laps))
        {
            Finish(_d.TimeUp() ? "timeup" : "complete");
            return;
        }
        _phase = Phase.Pause;
        if (_tally.Try > 0) Teach(s);
        Later(PauseS);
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
        _proj = null;
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        if (_d.Session is not { } s || _tally == null) return;
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["throws"] = _tally.Throws, ["spots"] = s.Spots.Count,
                                                 ["laps"] = _tally.Lap, ["cleared"] = _tally.ClearedCount,
                                                 ["self_blind_first"] = Math.Round(_tally.SelfBlindFirst, 1), ["test"] = _d.Test });
    }

    string HudBody()
    {
        if (_tally == null || Current is not { } s) return "UtilityDrill: no utility spots on this map yet";
        if (_phase == Phase.Done) return $"Session over · {_tally.Footer(0)}";
        var hint = _phase switch
        {
            Phase.Flying => "in the air..." + ReleaseHint(),
            Phase.Counting => (s.Fire ? $"burning: {_fx.Hit:0} HP so far" : "...") + ReleaseHint(),
            _ => (_shown ? "match angles: does not count · " : "") + $"{s.Bots.Count} enemies stood here in the match · {s.Goal}",
        };
        return _tally.Line(s) + "\n" + hint + "\n" + _tally.Footer(_d.SecondsLeft());
    }
}
