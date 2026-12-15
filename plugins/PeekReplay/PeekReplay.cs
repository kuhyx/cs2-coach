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
// The parts every drill shares (session, ready file, result lines, test bots, HUD) are
// plugins/DrillCore (the _d object); this file is the peek drill itself.
// F6 (css_peek_again) restarts the current rep, F7 (css_peek_next) skips the spot.
using System.Numerics;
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

    enum Phase { Idle, Replay, Fight, Pause, Done }

    Drill<Session> _d = null!;
    Progress? _progress;
    Phase _phase = Phase.Idle;
    float _repStart;
    float? _seenSince, _engageAt;
    string? _engageReason;
    bool? _firstHead;
    int _myHits;
    bool _pendingStart;

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = BotCommands,
            NoSession = "PeekReplay: no peek session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _progress = _d.Session == null ? null : new Progress(_d.Session.Spots.Count, _d.Session.WinsNeeded);
                _phase = Phase.Idle;
            },
            Begin = StartRep,
            HudBody = HudBody,
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterEventHandler<EventPlayerHurt>(OnHurt);
        RegisterEventHandler<EventPlayerDeath>(OnDeath);
        RegisterEventHandler<EventWeaponFire>(OnFire);
        AddCommand("css_peek_again", "PeekReplay: this rep again", (p, _) => Restart(skip: false));
        AddCommand("css_peek_next", "PeekReplay: next spot", (p, _) => Restart(skip: true));
        _d.Load(hotReload);
    }

    // ---- setup: one bot (the killer) on T, frozen until a rep starts
    static readonly string[] BotCommands =
        { "bot_join_team T", "bot_quota_mode normal", "bot_difficulty 3", "bot_chatter off", "bot_quota 1", "bot_stop 1" };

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
        _d.Started ??= DrillKit.Now();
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
        var me = _d.Me();
        var bot = _d.Bot();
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
        if (_d.Test && s.MeFrames.Count > 1) MoveBot(me, Path16.At(s.MeFrames, t));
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
        _d.Trace("engage: " + why);
        Server.ExecuteCommand("bot_stop 0");
    }

    HookResult OnFire(EventWeaponFire e, GameEventInfo info)
    {
        if (_phase == Phase.Replay && _d.IsMe(e.Userid) && !e.Weapon.Contains("knife") && Current is { } s)
            _engageAt ??= Server.CurrentTime + s.ReactS;
        return HookResult.Continue;
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        if (_phase is not (Phase.Replay or Phase.Fight)) return HookResult.Continue;
        if (_d.IsMe(e.Attacker) && _d.IsBot(e.Userid))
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
        if (_d.IsMe(e.Userid)) EndRep("lost");
        else if (_d.IsMe(e.Attacker)) EndRep("won", e.Headshot);
        else Restart(skip: false);  // he fell or the world killed him: no result, again
        return HookResult.Continue;
    }

    void EndRep(string result, bool headshot = false)
    {
        if (_progress == null || Current is not { } s) return;
        var won = result == "won";
        _d.Trace($"rep end: {result}");
        _firstHead ??= won ? headshot : null;  // a one-shot kill logs its hurt first; this is a fallback
        _progress.Record(won);
        _d.Row(new Dictionary<string, object?>
        {
            ["spot"] = _progress.Current + 1,
            ["label"] = s.Label, ["result"] = result, ["won"] = won, ["head_first"] = _firstHead, ["my_hits"] = _myHits,
            ["engage"] = _engageReason, ["secs"] = Math.Round(Server.CurrentTime - _repStart, 2),
            ["weapon"] = s.Me.Weapon, ["killer_weapon"] = s.Killer.Weapon,
        });
        _d.Flash(won ? (_firstHead == true ? "WON, head first" : "WON") : result == "lost" ? "LOST" : "Time: no kill", 2.5f);
        Server.ExecuteCommand("bot_stop 1");
        var cleared = _progress.Cleared(_progress.Current);
        if (_d.TimeUp() || !_progress.Next())
        {
            Finish(_d.TimeUp() ? "timeup" : "complete");
            return;
        }
        if (cleared) _d.Flash($"Spot cleared: {s.Label}", 2.5f);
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

    void Finish(string why)
    {
        _phase = Phase.Done;
        if (_progress == null) return;
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["cleared"] = _progress.ClearedCount, ["spots"] = _progress.Count });
    }
}
