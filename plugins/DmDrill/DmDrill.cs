// DmDrill: deathmatch with your own guns and one rule, on a local server.
//
// The coach writes csgo/dmdrill/session.json (coach.dmdrill: guns, rule, burst_max,
// limits, secs). Everyone respawns at random spawns; the T bots get a rifle and armor on
// every spawn; you get your gun, and the guns rotate (every secs / guns, or F7). Each of
// your kills is judged by the rule your matches call for:
//   tap  the burst that killed was at most burst_max bullets, and you were not moving at
//        its first shot (speed at or under the gun's limit)
//   hs   the kill was a headshot, and its burst was at most burst_max bullets
// A burst ends after Burst.GapS with no shot. The session is complete after `secs` of play.
// Self-test: the CT bot plays you, the T bots fight it; `secs` of play is complete.
//
// One JSON line per kill in csgo/dmdrill/results.jsonl; coach.dmdrill scores it (kills by
// the rule per 10 minutes). F6 (css_dm_again) respawns you, F7 (css_dm_next) is the next gun.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace DmDrill;

public sealed class DmDrill : BasePlugin
{
    public override string ModuleName => "DmDrill";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Deathmatch with your guns, kills counted by one rule";

    const float RespawnS = 2f;      // anyone still dead this long after dying is respawned
    const string BotGun = "weapon_ak47";
    const int Bots = 3;             // the server has 4 slots (coach.peekserver: -maxplayers 4): him and 3 bots

    enum Phase { Idle, Live, Done }

    Drill<Session> _d = null!;
    Tally? _tally;
    readonly Burst _burst = new();
    Phase _phase = Phase.Idle;
    float _start, _gunAt;

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[]
            {
                "bot_join_team T", "bot_quota_mode normal", "bot_difficulty 2", "bot_chatter off", $"bot_quota {Bots}",
                "bot_stop 0", "mp_respawn_on_death_t 1", "mp_respawn_on_death_ct 1", "mp_randomspawn 1",
                "mp_respawn_immunitytime 1", "mp_teammates_are_enemies 0",
            },
            TestBots = new[] { "bot_add_t", "bot_add_t", "bot_add_t", "bot_add_ct" },
            NoSession = "DmDrill: no deathmatch session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _tally = _d.Session is { } s ? new Tally(s.Guns.Count) : null;
                _phase = Phase.Idle;
            },
            Begin = Start,
            HudBody = HudBody,
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterEventHandler<EventPlayerSpawn>(OnSpawn);
        RegisterEventHandler<EventPlayerDeath>(OnDeath);
        RegisterEventHandler<EventWeaponFire>(OnFire);
        AddCommand("css_dm_again", "DmDrill: respawn", (p, _) => { if (_phase == Phase.Live && _d.Me() is { } me) me.Respawn(); });
        AddCommand("css_dm_next", "DmDrill: next gun", (p, _) => NextGun());
        _d.Load(hotReload);
    }

    string Gun => _d.Session is { Guns.Count: > 0 } s && _tally != null ? s.Guns[_tally.Gun] : BotGun;

    float GunS => _d.Session is { } s ? Math.Max(60f, (float)s.Secs / Math.Max(1, s.Guns.Count)) : 600f;

    void Start()
    {
        if (_phase != Phase.Idle || _d.Session == null) return;
        var me = _d.Me();
        _d.Trace($"start: me {me?.PlayerName}/{me?.Team}, rule {_d.Session.Rule}, guns {string.Join(",", _d.Session.Guns)}");
        if (me == null) return;
        if (me.Team != CsTeam.CounterTerrorist) me.ChangeTeam(CsTeam.CounterTerrorist);
        Server.ExecuteCommand("bot_stop 0");
        _start = _gunAt = Server.CurrentTime;
        _d.Started ??= DrillKit.Now();
        _phase = Phase.Live;
        _burst.Reset();
        foreach (var p in Utilities.GetPlayers().Where(p => p.IsValid && !p.IsHLTV && p.Team is CsTeam.Terrorist or CsTeam.CounterTerrorist))
        {
            if (!p.PawnIsAlive) p.Respawn();
            else Arm(p);
        }
        _d.Flash($"Rule: {_d.Session.RuleText}", 4f);
    }

    /// <summary>His gun for him; a rifle for a T bot. Both with full armor and a helmet.</summary>
    void Arm(CCSPlayerController p)
    {
        if (!p.IsValid || !p.PawnIsAlive) return;
        var gun = _d.IsMe(p) ? Gun : p.Team == CsTeam.Terrorist ? BotGun : null;
        if (gun == null) return;
        Game.Equip(p, new Side { Weapon = gun, Armor = 100, Helmet = true });
        AddTimer(0.1f, () => { if (p.IsValid) p.ExecuteClientCommandFromServer($"use {gun}"); });
    }

    HookResult OnSpawn(EventPlayerSpawn e, GameEventInfo info)
    {
        if (_phase != Phase.Live || e.Userid is not { } p) return HookResult.Continue;
        if (_d.IsMe(p)) _burst.Reset();
        // The game gives its default loadout right after the spawn event.
        AddTimer(0.15f, () => Arm(p), TimerFlags.STOP_ON_MAPCHANGE);
        return HookResult.Continue;
    }

    HookResult OnFire(EventWeaponFire e, GameEventInfo info)
    {
        if (_phase != Phase.Live || !_d.IsMe(e.Userid) || e.Userid is not { } me) return HookResult.Continue;
        var w = e.Weapon;
        if (w.Contains("knife") || w.Contains("grenade") || w.Contains("flashbang") || w.Contains("molotov") || w.Contains("decoy"))
            return HookResult.Continue;
        _burst.Shot(Server.CurrentTime, Game.Speed(me));
        return HookResult.Continue;
    }

    HookResult OnDeath(EventPlayerDeath e, GameEventInfo info)
    {
        if (_phase != Phase.Live || _d.Session is not { } s || _tally == null || e.Userid is not { } dead)
            return HookResult.Continue;
        AddTimer(RespawnS, () =>
        {
            if (_phase == Phase.Live && dead.IsValid && !dead.PawnIsAlive && dead.Team is CsTeam.Terrorist or CsTeam.CounterTerrorist)
                dead.Respawn();
        }, TimerFlags.STOP_ON_MAPCHANGE);
        if (_d.IsMe(dead))
        {
            _tally.Deaths++;
            _burst.Reset();
            // A row per death too: a session with no kill yet still shows it ran (scores read kill rows only).
            _d.Row(new Dictionary<string, object?>
            {
                ["result"] = "died", ["by"] = e.Weapon, ["at"] = Math.Round(Server.CurrentTime - _start, 1),
            });
            return HookResult.Continue;
        }
        if (!_d.IsMe(e.Attacker) || e.Attacker is not { } me) return HookResult.Continue;
        var weapon = string.IsNullOrEmpty(e.Weapon) ? Gun : e.Weapon.StartsWith("weapon_") ? e.Weapon : "weapon_" + e.Weapon;
        var burst = _burst.Count;
        var speed = _burst.Speed ?? Game.Speed(me);
        var moving = speed > s.Limit(weapon, Gun);
        var ok = Tally.Judge(s.Rule, burst, s.BurstMax, moving, e.Headshot);
        _tally.Kill(ok);
        _d.Row(new Dictionary<string, object?>
        {
            ["weapon"] = weapon, ["headshot"] = e.Headshot, ["rule_ok"] = ok, ["result"] = ok ? "ok" : "broke",
            ["burst"] = burst, ["speed"] = Math.Round(speed, 1), ["moving"] = moving,
            ["at"] = Math.Round(Server.CurrentTime - _start, 1),
        });
        _d.Trace($"kill with {weapon}: burst {burst}, {speed:0} u/s, hs {e.Headshot}: {(ok ? "ok" : "broke the rule")}");
        _d.Flash(ok ? "KILL · by the rule" : Why(s, burst, moving), 1.5f);
        return HookResult.Continue;
    }

    static string Why(Session s, int burst, bool moving) =>
        burst > s.BurstMax ? $"kill not counted: {burst} bullets (max {s.BurstMax})"
        : s.Rule == "hs" ? "kill not counted: no headshot"
        : moving ? "kill not counted: you were moving" : "kill not counted";

    void NextGun()
    {
        if (_phase != Phase.Live || _tally == null) return;
        _tally.NextGun();
        _gunAt = Server.CurrentTime;
        if (_d.Me() is { } me) Arm(me);
        _d.Flash($"Next gun: {Gun.Replace("weapon_", "")}", 2f);
    }

    void OnTick()
    {
        if (_phase != Phase.Live || _d.Session is not { } s) return;
        var now = Server.CurrentTime;
        if (now - _start >= s.Secs)
        {
            Finish("complete");
            return;
        }
        if (_d.TimeUp())
        {
            Finish("timeup");
            return;
        }
        if (s.Guns.Count > 1 && now - _gunAt >= GunS) NextGun();
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        Server.ExecuteCommand("bot_stop 1");
        if (_tally == null) return;
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = why, ["secs"] = (int)Math.Round(Server.CurrentTime - _start), ["kills"] = _tally.Kills,
            ["ok"] = _tally.Ok, ["deaths"] = _tally.Deaths,
        });
        _d.Flash($"Session over: {_tally.Ok} kills by the rule of {_tally.Kills}", 10f);
    }

    string HudBody()
    {
        if (_tally == null || _d.Session is not { } s) return "DmDrill: no session";
        var left = _phase == Phase.Live ? Math.Min(s.Secs - (Server.CurrentTime - _start), _d.SecondsLeft()) : 0;
        if (_phase == Phase.Done) return $"Session over · {_tally.Footer(0)}";
        return $"Rule: {s.RuleText} · {Gun.Replace("weapon_", "")}\n{_tally.Footer(left)}";
    }
}
