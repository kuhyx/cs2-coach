// SprayDrill: spray control at your own duel distances, with your own guns, on a local server.
//
// The coach writes csgo/spraydrill/session.json (coach.spraydrill: map, spots, minutes).
// Each spot: you stand where you stood when a killer opened fire on you in a match, facing
// where he stood, with the gun you had (or your main spray gun). A bot stands there, still,
// with a knife only, and cannot die (health refilled). Spray into him: the plugin counts the
// first 10 bullets of every spray and how many hit the head, neck or torso (exactly, per
// bullet). Your magazine refills after each spray. A few sprays, then the next spot.
//
// One JSON line per spray in csgo/spraydrill/results.jsonl; coach.spraydrill scores it
// (median hits of 10). F6 (css_spray_again) puts you back on the spot, F7 (css_spray_next) skips.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace SprayDrill;

public sealed class SprayDrill : BasePlugin
{
    public override string ModuleName => "SprayDrill";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Spray control at your duel distances with your guns: hits of 10 per spray";

    const float GapS = 0.3f;         // no shot this long: the spray is over
    const float PauseS = 2f;
    const int BotHealth = 10000;     // the bot never dies (refilled on every hit)
    static readonly HashSet<int> OnTarget = new() { 1, 2, 3, 8 };  // head, chest, stomach, neck

    enum Phase { Idle, Ready, Pause, Done }

    Drill<Session> _d = null!;
    Tally? _tally;
    Phase _phase = Phase.Idle;
    int _bullets, _hits;
    float _lastShot;
    bool _pendingStart;

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[] { "bot_join_team T", "bot_quota_mode normal", "bot_difficulty 3", "bot_chatter off", "bot_quota 1", "bot_stop 1" },
            NoSession = "SprayDrill: no spray session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _tally = _d.Session is { } s ? new Tally(s.Spots.Count, s.PerSpot) : null;
                _phase = Phase.Idle;
            },
            Begin = StartSpot,
            HudBody = HudBody,
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterEventHandler<EventPlayerHurt>(OnHurt);
        RegisterEventHandler<EventPlayerDeath>(OnDeath);
        RegisterEventHandler<EventWeaponFire>(OnFire);
        AddCommand("css_spray_again", "SprayDrill: back on the spot", (p, _) => Again(skip: false));
        AddCommand("css_spray_next", "SprayDrill: next spot", (p, _) => Again(skip: true));
        _d.Load(hotReload);
    }

    Spot? Current => _d.Session is { Spots.Count: > 0 } s && _tally != null ? s.Spots[_tally.Current] : null;

    void StartSpot()
    {
        _pendingStart = false;
        if (_phase == Phase.Done || Current is not { } s) return;
        var me = _d.Me();
        var bot = _d.Bot();
        _d.Trace($"start spot: phase {_phase}, me {me?.PlayerName}/{me?.Team}, bot {bot?.PlayerName}/{bot?.Team}");
        if (me == null) return;
        if (bot == null)
        {
            Server.ExecuteCommand(_d.Test ? "bot_add_t" : "bot_quota 1");
            Later(1f);
            return;
        }
        if (me.Team != CsTeam.CounterTerrorist) me.ChangeTeam(CsTeam.CounterTerrorist);
        if (bot.Team != CsTeam.Terrorist) bot.ChangeTeam(CsTeam.Terrorist);
        if (!me.PawnIsAlive || !bot.PawnIsAlive)
        {
            if (!me.PawnIsAlive) me.Respawn();
            if (!bot.PawnIsAlive) bot.Respawn();
            Later(0.3f);
            return;
        }
        Game.Equip(me, new Side { Weapon = s.Weapon, Health = 100, Armor = 100, Helmet = true });
        bot.RemoveWeapons();
        bot.GiveNamedItem("weapon_knife");
        SetHealth(bot, BotHealth);
        if (_d.Test) SetHealth(me, BotHealth);  // the bot playing me is shot at by nobody, but to be sure
        Game.Place(me, s.Me);
        Game.Place(bot, s.Killer);
        Game.Freeze(bot, true);  // he stays put
        // Self-test: the bot playing me needs its AI to shoot; the target cannot move or shoot.
        Server.ExecuteCommand(_d.Test ? "bot_stop 0" : "bot_stop 1");
        _bullets = _hits = 0;
        _d.Started ??= DrillKit.Now();
        _phase = Phase.Ready;
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Weapon}"); });
    }

    static void SetHealth(CCSPlayerController c, int hp)
    {
        if (c.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = hp;
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
    }

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartSpot, TimerFlags.STOP_ON_MAPCHANGE);
    }

    HookResult OnFire(EventWeaponFire e, GameEventInfo info)
    {
        if (_phase != Phase.Ready || !_d.IsMe(e.Userid) || e.Weapon.Contains("knife")) return HookResult.Continue;
        var now = Server.CurrentTime;
        if (_bullets > 0 && now - _lastShot > GapS) EndSpray();
        _bullets++;
        _lastShot = now;
        return HookResult.Continue;
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        // Only while this drill plays: every drill plugin is loaded, the others' bots must die.
        if (_phase is Phase.Idle or Phase.Done || !_d.IsBot(e.Userid) || e.Userid is not { } bot) return HookResult.Continue;
        SetHealth(bot, BotHealth);
        if (_phase == Phase.Ready && _d.IsMe(e.Attacker) && _bullets > 0 && _bullets <= Bullets && OnTarget.Contains(e.Hitgroup))
            _hits = Math.Min(_hits + 1, _bullets);
        return HookResult.Continue;
    }

    HookResult OnDeath(EventPlayerDeath e, GameEventInfo info)
    {
        if (_phase is Phase.Ready && e.Userid != null && (_d.IsMe(e.Userid) || _d.IsBot(e.Userid)))
        {
            _bullets = 0;  // a death mid-spray: no score for it
            Again(skip: false);
        }
        return HookResult.Continue;
    }

    int Bullets => _d.Session?.Bullets ?? 10;

    void OnTick()
    {
        if (_phase == Phase.Ready && _bullets > 0 && Server.CurrentTime - _lastShot > GapS) EndSpray();
    }

    void EndSpray()
    {
        if (_d.Session is not { } session || _tally == null || Current is not { } s) return;
        var n = Math.Min(_bullets, Bullets);
        var hits = Math.Min(_hits, n);
        _bullets = _hits = 0;
        Refill();
        if (n < 2) return;  // a tap is not a spray
        var full = n >= session.MinBullets;
        var of10 = (int)Math.Round(hits * 10.0 / n, MidpointRounding.ToEven);
        _d.Row(new Dictionary<string, object?>
        {
            ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["result"] = full ? "spray" : "burst", ["dist"] = s.Dist, ["weapon"] = s.Weapon,
            ["bullets"] = n, ["hits"] = hits, ["hits_of_10"] = of10,
        });
        _d.Trace($"spray: {hits}/{n} on target ({of10} of 10){(full ? "" : ", too short")}");
        _d.Flash(full ? $"{of10}/10 on target" : $"{hits}/{n}: hold for {session.MinBullets}+ bullets", PauseS);
        if (!full) return;
        var nextSpot = _tally.Record(of10);
        if (_d.TimeUp() || _tally.Done(session.Laps))
        {
            Finish(_d.TimeUp() ? "timeup" : "complete");
            return;
        }
        if (!nextSpot) return;
        _phase = Phase.Pause;
        Later(PauseS);
    }

    /// <summary>A full magazine for the next spray.</summary>
    void Refill()
    {
        var w = _d.Me()?.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value;
        if (w == null) return;
        w.Clip1 = w.GetVData<CBasePlayerWeaponVData>()?.MaxClip1 ?? 30;
        Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_iClip1");
    }

    void Again(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _tally == null) return;
        if (skip) _tally.Skip();
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        Server.ExecuteCommand("bot_stop 1");
        if (_d.Session is not { } s || _tally == null) return;
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["sprays"] = _tally.Sprays, ["spots"] = s.Spots.Count });
    }

    string HudBody()
    {
        if (_tally == null || Current is not { } s) return "SprayDrill: no lost duels with a trace on this map yet";
        if (_phase == Phase.Done) return $"Session over · {_tally.Footer(0)}";
        return _tally.Line(s) + "\n" + _tally.Footer(_d.SecondsLeft());
    }
}
