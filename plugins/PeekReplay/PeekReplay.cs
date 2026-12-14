// PeekReplay: your lost duels from Premier demos, replayed on a local dedicated server.
//
// The coach writes csgo/peekreplay/session.json (map, spots, wins needed, minutes) and
// starts the server. Each rep: you stand where you stood 4 s before you died, with your
// gun, health and armor; one expert bot is the killer, with his. The bot walks and looks
// the way he did (his recorded path, interpolated to the tick) until he opened fire in
// the match, saw you for his reaction time, heard you shoot, or got hit. Then he fights
// for real. The rep ends when one of you dies (or after a timeout); the next spot comes up
// on its own. A spot is cleared after N wins; all cleared (or time up) ends the session.
//
// Every rep is one JSON line in csgo/peekreplay/results.jsonl; coach.peekreplay scores it.
// F6 (css_peek_again) restarts the current rep, F7 (css_peek_next) skips the spot.
using System.Numerics;
using System.Text.Json;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Commands;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using Microsoft.Extensions.Logging;

namespace PeekReplay;

public sealed class PeekReplay : BasePlugin
{
    public override string ModuleName => "PeekReplay";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Replays your lost duels against a bot that moves like your killer did";

    const float RepExtraS = 8f;     // a rep may run this long after the recorded death
    const float PauseS = 2.5f;      // between reps: the result stays on screen
    const float BotLeadS = 0.15f;   // engage this much before his first recorded shot (bot aim time)
    const int HitgroupHead = 1;

    enum Phase { Idle, Replay, Fight, Pause, Done }

    string _dir = "";
    Session? _session;
    Progress? _progress;
    Phase _phase = Phase.Idle;
    float _repStart;
    float? _seenSince, _engageAt;
    string? _engageReason;
    bool? _firstHead;
    int _myHits;
    double? _sessionStart;
    string _flash = "";
    float _flashUntil;
    bool _pendingStart;

    public override void Load(bool hotReload)
    {
        _dir = Path.GetFullPath(Path.Combine(ModuleDirectory, "..", "..", "..", "..", "peekreplay"));
        Directory.CreateDirectory(_dir);
        RegisterListener<Listeners.OnMapStart>(OnMapStart);
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterEventHandler<EventPlayerConnectFull>(OnConnect);
        RegisterEventHandler<EventPlayerHurt>(OnHurt);
        RegisterEventHandler<EventPlayerDeath>(OnDeath);
        RegisterEventHandler<EventWeaponFire>(OnFire);
        AddCommand("css_peek_again", "PeekReplay: this rep again", (p, _) => Restart(skip: false));
        AddCommand("css_peek_next", "PeekReplay: next spot", (p, _) => Restart(skip: true));
        if (hotReload) OnMapStart(Server.MapName);
    }

    // ---- setup

    void OnMapStart(string map)
    {
        _session = Session.Load(Path.Combine(_dir, "session.json"));
        if (_session != null && _session.Map != map) _session = null;
        _progress = _session == null ? null : new Progress(_session.Spots.Count, _session.WinsNeeded);
        _phase = Phase.Idle;
        _sessionStart = null;
        AddTimer(1f, () =>
        {
            foreach (var c in ServerCommands) Server.ExecuteCommand(c);
            if (_session == null) return;
            AddTimer(1f, () => File.WriteAllText(Path.Combine(_dir, "ready.json"),
                JsonSerializer.Serialize(new { session = _session.Id, map, t = Now() })));
        }, TimerFlags.STOP_ON_MAPCHANGE);
        AddTimer(0.5f, Hud, TimerFlags.REPEAT | TimerFlags.STOP_ON_MAPCHANGE);
    }

    static readonly string[] ServerCommands =
    {
        "sv_cheats 1", "sv_hibernate_when_empty 0", "mp_do_warmup_period 0", "mp_warmuptime 0", "mp_warmup_end",
        "mp_freezetime 0", "mp_roundtime 60", "mp_roundtime_defuse 60", "mp_roundtime_hostage 60", "mp_timelimit 0",
        "mp_ignore_round_win_conditions 1", "mp_respawn_on_death_ct 0", "mp_respawn_on_death_t 0",
        "mp_autoteambalance 0", "mp_limitteams 0", "mp_autokick 0", "mp_humanteam CT", "mp_force_pick_time 1",
        "mp_death_drop_gun 0", "mp_death_drop_grenade 0", "mp_buytime 0", "mp_buy_anywhere 0", "mp_free_armor 0",
        "mp_give_player_c4 0", "mp_ct_default_secondary \"\"", "mp_t_default_secondary \"\"",
        "bot_join_team T", "bot_quota_mode normal", "bot_difficulty 3", "bot_chatter off", "bot_quota 1", "bot_stop 1",
    };

    HookResult OnConnect(EventPlayerConnectFull e, GameEventInfo info)
    {
        var p = e.Userid;
        if (p == null || p.IsBot || _session == null) return HookResult.Continue;
        AddTimer(1f, () => { if (p.IsValid && p.Team != CsTeam.CounterTerrorist) p.ChangeTeam(CsTeam.CounterTerrorist); });
        AddTimer(2.5f, StartRep);
        return HookResult.Continue;
    }

    static CCSPlayerController? Me() =>
        Utilities.GetPlayers().FirstOrDefault(p => p.IsValid && !p.IsBot && !p.IsHLTV && p.Connected == PlayerConnectedState.Connected);

    static CCSPlayerController? Bot() =>
        Utilities.GetPlayers().FirstOrDefault(p => p.IsValid && p.IsBot && !p.IsHLTV);

    Spot? Current => _session != null && _progress != null && _progress.Count > 0 ? _session.Spots[_progress.Current] : null;

    static double Now() => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() / 1000.0;

    // ---- a rep

    void StartRep()
    {
        _pendingStart = false;
        if (_phase == Phase.Done || Current == null) return;
        var me = Me();
        var bot = Bot();
        if (me == null) return;  // starts when the player is in (OnConnect)
        if (bot == null)
        {
            Server.ExecuteCommand("bot_quota 1");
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
        Equip(me, s.Me);
        Equip(bot, s.Killer);
        var p = me.PlayerPawn.Value;
        if (p != null && s.Me.Pos is { Length: 3 } pos)
        {
            var ang = s.Me.Ang is { Length: 2 } a ? new Vector3(a[0], a[1], 0) : Vector3.Zero;
            p.Teleport(new Vector3(pos[0], pos[1], pos[2]), ang, Vector3.Zero);
        }
        MoveBot(bot, Path16.At(s.Frames, s.Start));
        _repStart = Server.CurrentTime;
        _seenSince = _engageAt = null;
        _engageReason = null;
        _firstHead = null;
        _myHits = 0;
        _sessionStart ??= Now();
        _phase = Phase.Replay;
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Me.Weapon}"); });
    }

    static void Equip(CCSPlayerController c, Side s)
    {
        c.RemoveWeapons();
        c.GiveNamedItem("weapon_knife");
        c.GiveNamedItem(s.Weapon);
        var pawn = c.PlayerPawn.Value;
        if (pawn == null) return;
        pawn.Health = s.Health > 0 ? s.Health : 100;
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
        pawn.ArmorValue = s.Armor;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_ArmorValue");
        if (pawn.ItemServices != null)
        {
            new CCSPlayer_ItemServices(pawn.ItemServices.Handle).HasHelmet = s.Helmet;
            Utilities.SetStateChanged(pawn, "CBasePlayerPawn", "m_pItemServices");
        }
    }

    static void MoveBot(CCSPlayerController bot, Pose q)
    {
        var pawn = bot.PlayerPawn.Value;
        if (pawn == null) return;
        pawn.Teleport(new Vector3(q.X, q.Y, q.Z), new Vector3(q.Pitch, q.Yaw, 0), new Vector3(q.Vx, q.Vy, q.Vz));
        pawn.EyeAngles.X = q.Pitch;
        pawn.EyeAngles.Y = q.Yaw;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_angEyeAngles");
    }

    void OnTick()
    {
        if (_phase is not (Phase.Replay or Phase.Fight) || Current is not { } s) return;
        var now = Server.CurrentTime;
        if (now - _repStart > s.End - s.Start + RepExtraS)
        {
            EndRep("timeout");
            return;
        }
        if (_phase != Phase.Replay) return;
        var t = s.Start + (now - _repStart);
        var me = Me();
        var bot = Bot();
        if (me == null || bot == null) return;
        if (t >= s.EngageT - BotLeadS) { Engage("his shot"); return; }
        if (_engageAt is { } at && now >= at) { Engage("heard you"); return; }
        if (SeesMe(me, bot))
        {
            _seenSince ??= now;
            if (now - _seenSince >= s.ReactS) { Engage("saw you"); return; }
        }
        else
        {
            _seenSince = null;
        }
        MoveBot(bot, Path16.At(s.Frames, t));
    }

    /// <summary>The game's own spotting (radar): my pawn is spotted by the bot's slot.</summary>
    static bool SeesMe(CCSPlayerController me, CCSPlayerController bot)
    {
        var pawn = me.PlayerPawn.Value;
        if (pawn == null) return false;
        var mask = pawn.EntitySpottedState.SpottedByMask;
        var slot = bot.Slot;
        return slot is >= 0 and < 64 && (mask[slot / 32] & (1u << (slot % 32))) != 0;
    }

    void Engage(string why)
    {
        _phase = Phase.Fight;
        _engageReason = why;
        Server.ExecuteCommand("bot_stop 0");
    }

    HookResult OnFire(EventWeaponFire e, GameEventInfo info)
    {
        if (_phase == Phase.Replay && e.Userid is { IsBot: false } && !e.Weapon.Contains("knife") && Current is { } s)
            _engageAt ??= Server.CurrentTime + s.ReactS;
        return HookResult.Continue;
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        if (_phase is not (Phase.Replay or Phase.Fight)) return HookResult.Continue;
        if (e.Attacker is { IsBot: false } && e.Userid is { IsBot: true })
        {
            _firstHead ??= e.Hitgroup == HitgroupHead;
            _myHits++;
            if (_phase == Phase.Replay) Engage("got hit");
        }
        return HookResult.Continue;
    }

    HookResult OnDeath(EventPlayerDeath e, GameEventInfo info)
    {
        if (_phase is not (Phase.Replay or Phase.Fight) || e.Userid == null) return HookResult.Continue;
        if (!e.Userid.IsBot) EndRep("lost");
        else if (e.Attacker is { IsBot: false }) EndRep("won", e.Headshot);
        else Restart(skip: false);  // he fell or the world killed him: no result, again
        return HookResult.Continue;
    }

    void EndRep(string result, bool headshot = false)
    {
        if (_session == null || _progress == null || Current is not { } s) return;
        var won = result == "won";
        _firstHead ??= won ? headshot : null;  // a one-shot kill logs its hurt first; this is a fallback
        _progress.Record(won);
        Append(new Dictionary<string, object?>
        {
            ["t"] = Now(), ["session"] = _session.Id, ["map"] = _session.Map, ["spot"] = _progress.Current + 1,
            ["label"] = s.Label, ["result"] = result, ["won"] = won, ["head_first"] = _firstHead, ["my_hits"] = _myHits,
            ["engage"] = _engageReason, ["secs"] = Math.Round(Server.CurrentTime - _repStart, 2),
            ["weapon"] = s.Me.Weapon, ["killer_weapon"] = s.Killer.Weapon,
        });
        Flash(won ? (_firstHead == true ? "WON, head first" : "WON") : result == "lost" ? "LOST" : "Time: no kill", 2.5f);
        Server.ExecuteCommand("bot_stop 1");
        var cleared = _progress.Cleared(_progress.Current);
        if (TimeUp() || !_progress.Next())
        {
            Finish(TimeUp() ? "timeup" : "complete");
            return;
        }
        if (cleared) Flash($"Spot cleared: {s.Label}", 2.5f);
        _phase = Phase.Pause;
        Later(PauseS);
    }

    void Restart(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _progress == null) return;
        Server.ExecuteCommand("bot_stop 1");
        if (skip && !_progress.Next()) return;
        _phase = Phase.Pause;
        Later(0.2f);
    }

    bool TimeUp() => _session != null && _sessionStart is { } t0 && Now() - t0 >= _session.Minutes * 60;

    void Finish(string why)
    {
        _phase = Phase.Done;
        if (_session == null || _progress == null) return;
        Append(new Dictionary<string, object?>
        {
            ["t"] = Now(), ["session"] = _session.Id, ["map"] = _session.Map, ["event"] = why,
            ["cleared"] = _progress.ClearedCount, ["spots"] = _progress.Count,
        });
    }

    void Append(Dictionary<string, object?> row)
    {
        try
        {
            File.AppendAllText(Path.Combine(_dir, "results.jsonl"), JsonSerializer.Serialize(row) + "\n");
        }
        catch (IOException ex)
        {
            Logger.LogWarning("PeekReplay: could not write a result: {Message}", ex.Message);
        }
    }

    // ---- screen

    void Flash(string text, float s)
    {
        _flash = text;
        _flashUntil = Server.CurrentTime + s;
    }

    void Hud()
    {
        var me = Me();
        if (me == null) return;
        if (_session == null || _progress == null)
        {
            me.PrintToCenterHtml("PeekReplay: no peek session for this map (start the drill from the coach)", 1);
            return;
        }
        if (_progress.Count == 0)
        {
            me.PrintToCenterHtml("PeekReplay: no lost duels with a replay on this map yet", 1);
            return;
        }
        var left = _session.Minutes * 60 - (_sessionStart is { } t0 ? Now() - t0 : 0);
        string body;
        if (_phase == Phase.Done)
        {
            body = _progress.Done
                ? $"<font color='#7f7'>All {_progress.Count} spots cleared: session complete</font>"
                : $"<font color='#fc6'>Time's up: {_progress.ClearedCount}/{_progress.Count} spots cleared</font>";
        }
        else
        {
            var s = Current!;
            body = $"<font color='#9cf'>{Esc(_progress.Line(s.Label))}</font><br>" +
                   $"<font class='fontSize-s'>{Esc(_progress.Footer(left))}</font>";
        }
        if (Server.CurrentTime < _flashUntil) body = $"<font color='#fff'><b>{Esc(_flash)}</b></font><br>" + body;
        me.PrintToCenterHtml(body, 1);
    }

    static string Esc(string s) => s.Replace("&", "&amp;").Replace("<", "&lt;").Replace(">", "&gt;");
}
