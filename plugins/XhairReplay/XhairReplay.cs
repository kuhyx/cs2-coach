// XhairReplay: crosshair placement at the spots where you lost duels, on a local server.
//
// The coach writes csgo/xhairreplay/session.json (coach.xhairreplay: map, spots, minutes).
// Each rep: you start 1.5 s before the killer opened fire in the match, where you stood
// then, looking where you looked, with your gun, health and armor. A bot stands where the
// killer stood at that moment, looking where he looked, and holds still. When you first see
// him (the game's own spotting), the plugin takes how far your crosshair is from his head,
// in degrees. Then he fights back after the killer's own reaction time (or once you shoot),
// counted from when your gun can fire (a slow draw, like the CZ75's, is not held against you).
// Crosshair height is judged then too (no earlier than GraceS into the rep, since a rep starts
// with the match's view): more than the session's height_tol units above or below his head
// ends the rep at once as FAILED (result "height"), whatever comes after.
// The rep ends when one of you dies or after a timeout; the next spot comes up on its own.
//
// One JSON line per rep in csgo/xhairreplay/results.jsonl; coach.xhairreplay scores it
// (median degrees off, clean runs: RunLen reps won with every hit on the head, height kept).
// After each rep, until the next starts, a picture in front of his view shows what went wrong,
// with no words (Picture.cs): the bot's head, the height band, his crosshair when height was
// judged, an arrow to the head, the match's miss, and won or lost.
// F6 (css_xhair_again) restarts the rep, F7 (css_xhair_next) skips the spot.
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace XhairReplay;

public sealed class XhairReplay : BasePlugin
{
    public override string ModuleName => "XhairReplay";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Crosshair placement where you lost duels: degrees off his head at first sight";

    const float RepExtraS = 6f;     // a rep may run this long after contact
    const float PauseS = 2.5f;      // between reps: the result stays on screen
    const float HeadZ = 64f;        // a standing player's head over his feet
    const float GraceS = 0.5f;      // crosshair height is judged no earlier than this into a rep
    const int HitgroupHead = 1;

    enum Phase { Idle, Hold, Fight, Pause, Done }

    Drill<Session> _d = null!;
    Tally? _tally;
    Phase _phase = Phase.Idle;
    float _repStart;
    float? _seenAt, _engageAt, _firstHitAt;
    float? _offDeg, _heightOff, _sideOff;
    float? _sideU, _ground;  // when height was judged: crosshair right of the head, his distance
    Board? _view;            // his view on the last tick he was alive: the picture hangs there
    string _why = "";
    int _hits, _headHits;
    bool _pendingStart;

    public override void Unload(bool hotReload) => Marks.Clear();  // a reload: Marks.cs

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[] { "bot_join_team T", "bot_quota_mode normal", "bot_difficulty 3", "bot_chatter off", "bot_quota 1", "bot_stop 1" },
            NoSession = "XhairReplay: no crosshair session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _tally = _d.Session is { } s ? new Tally(s.Spots.Count, s.RunLen) : null;
                if (_tally != null && _d.Kept<Tally.Saved>() is { } k) _tally.Load(k);
                _phase = Phase.Idle;
            },
            State = () => _tally?.Save(),
            Begin = StartRep,
            HudBody = HudBody,
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterEventHandler<EventPlayerHurt>(OnHurt);
        RegisterEventHandler<EventPlayerDeath>(OnDeath);
        RegisterEventHandler<EventWeaponFire>(OnFire);
        AddCommand("css_xhair_again", "XhairReplay: this rep again", (p, _) => Restart(skip: false));
        AddCommand("css_xhair_next", "XhairReplay: next spot", (p, _) => Restart(skip: true));
        _d.Load(hotReload);
    }

    Spot? Current => _d.Session is { Spots.Count: > 0 } s && _tally != null ? s.Spots[_tally.Current] : null;

    // ---- a rep

    void StartRep()
    {
        _pendingStart = false;
        if (_phase == Phase.Done || Current is not { } s) return;
        var me = _d.Me();
        var bot = _d.Bot();
        _d.Trace($"start rep: phase {_phase}, me {me?.PlayerName}/{me?.Team}, bot {bot?.PlayerName}/{bot?.Team}");
        if (me == null) return;  // starts when the player is in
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
        Game.Equip(me, s.Me);
        Game.Equip(bot, s.Killer);
        Game.Place(me, s.Me);
        Game.Place(bot, s.Killer);
        _repStart = Server.CurrentTime;
        _seenAt = _engageAt = _firstHitAt = _offDeg = _heightOff = _sideOff = _sideU = _ground = null;
        _view = null;
        Marks.Clear();
        _hits = _headHits = 0;
        _why = "";
        _d.Started ??= DrillKit.Now();
        _phase = Phase.Hold;
        AddTimer(0.1f, () =>
        {
            if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Me.Weapon}");
            if (bot.IsValid) bot.ExecuteClientCommandFromServer($"use {s.Killer.Weapon}");
        });
    }

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartRep, TimerFlags.STOP_ON_MAPCHANGE);
    }

    void OnTick()
    {
        if (_phase is not (Phase.Hold or Phase.Fight) || Current is not { } s) return;
        var now = Server.CurrentTime;
        var t = now - _repStart;
        if (t > s.Lead + RepExtraS)
        {
            EndRep("timeout");
            return;
        }
        var me = _d.Me();
        var bot = _d.Bot();
        if (me == null || bot == null) return;
        if (me.PawnIsAlive && me.PlayerPawn.Value is { AbsOrigin: { } o } mp)
            _view = new Board(new Vector3(o.X, o.Y, o.Z + (mp.ViewOffset?.Z ?? HeadZ)), mp.EyeAngles.X, mp.EyeAngles.Y);
        if (_seenAt == null && Game.Spotted(bot, me))
        {
            _seenAt = now;
            _offDeg = OffDeg(me, bot);
            _d.Trace($"first sight at {t:0.00}s: {_offDeg}° off (match {s.MatchDeg}°)");
        }
        if (_seenAt != null && _heightOff == null && t >= GraceS && (_heightOff = Judge(me, bot)) is { } h
            && _d.Session is { HeightTol: > 0 } ss && Math.Abs(h) > ss.HeightTol)
        {
            _d.Trace($"crosshair height {h}u at {t:0.00}s (allowed {ss.HeightTol}u)");
            if (!_d.Test) { EndRep("height"); return; }  // the self-test bot's view is the match's
        }
        if (_phase != Phase.Hold) return;
        if (_d.Test && s.MeFrames.Count > 1) Game.Move(me, Path16.At(s.MeFrames, t));
        if (_engageAt is { } at && now >= at) { Engage(_why); return; }
        if (Game.Spotted(me, bot)) Arm(now + s.ReactS, "saw you");
        else if (_seenAt != null) Arm(now + s.ReactS, "you saw him");
    }

    /// <summary>Degrees between my view and the bot's head, now.</summary>
    static float? OffDeg(CCSPlayerController me, CCSPlayerController bot)
    {
        var mp = me.PlayerPawn.Value;
        var bp = bot.PlayerPawn.Value;
        if (mp?.AbsOrigin is not { } eye || bp?.AbsOrigin is not { } head) return null;
        var ez = eye.Z + (mp.ViewOffset?.Z ?? HeadZ);
        return Aim.OffDeg(eye.X, eye.Y, ez, mp.EyeAngles.X, mp.EyeAngles.Y, head.X, head.Y, head.Z + HeadZ);
    }

    /// <summary>Units my crosshair sits above (+) or below (-) the bot's head, now; also keeps
    /// the side error (degrees and units) and his distance, for the picture.</summary>
    float? Judge(CCSPlayerController me, CCSPlayerController bot)
    {
        var mp = me.PlayerPawn.Value;
        var bp = bot.PlayerPawn.Value;
        if (mp?.AbsOrigin is not { } o || bp?.AbsOrigin is not { } b) return null;
        var eye = new Vector3(o.X, o.Y, o.Z + (mp.ViewOffset?.Z ?? HeadZ));
        var head = new Vector3(b.X, b.Y, b.Z + HeadZ);
        float pitch = mp.EyeAngles.X, yaw = mp.EyeAngles.Y;
        _sideOff = Aim.SideOff(eye.X, eye.Y, yaw, head.X, head.Y);
        _ground = MathF.Sqrt((head.X - eye.X) * (head.X - eye.X) + (head.Y - eye.Y) * (head.Y - eye.Y));
        _sideU = -_ground * MathF.Tan(_sideOff.Value * MathF.PI / 180);  // SideOff: + is left
        return Aim.HeightOff(eye.X, eye.Y, eye.Z, pitch, head.X, head.Y, head.Z);
    }

    /// <summary>The picture for the pause (Picture.cs), where he was looking.</summary>
    void Show(Session session, Spot s, string result, bool clean)
    {
        if (_view is not { } v) return;
        var ok = HeightKept(session) && Math.Abs(_sideOff ?? 0) <= 3f;
        Picture.Draw(v, result, clean, _heightOff, _sideU, _ground, s.MatchDeg, session.HeightTol, ok);
    }

    void Arm(float at, string why)
    {
        if (_engageAt != null) return;
        _engageAt = Math.Max(at, GunReady() + (Current?.ReactS ?? 0));
        _why = why;
    }

    /// <summary>When my gun can first fire: its draw starts with the rep, and the CZ75 takes long
    /// to come out, so he waits for it, then his reaction (kuhy, 2026-12-17, Mirage spot 4 with
    /// the CZ: "I don't have time to react before I can shoot it, so I almost always fail").</summary>
    float GunReady()
    {
        var now = Server.CurrentTime;
        if (_d.Me()?.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value is not { } w) return now;
        return now + Math.Max(0, w.NextPrimaryAttackTick - Server.TickCount) * Server.TickInterval;
    }

    void Engage(string why)
    {
        _phase = Phase.Fight;
        _d.Trace($"engage: {why}, he holds {_d.Bot()?.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value?.DesignerName}");
        Server.ExecuteCommand("bot_stop 0");
    }

    HookResult OnFire(EventWeaponFire e, GameEventInfo info)
    {
        if (_phase == Phase.Hold && _d.IsMe(e.Userid) && !e.Weapon.Contains("knife") && Current is { } s)
            Arm(Server.CurrentTime + s.ReactS, "heard you");
        return HookResult.Continue;
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        if (_phase is not (Phase.Hold or Phase.Fight)) return HookResult.Continue;
        if (_d.IsMe(e.Attacker) && _d.IsBot(e.Userid))
        {
            _hits++;
            if (e.Hitgroup == HitgroupHead) _headHits++;
            _firstHitAt ??= Server.CurrentTime;
            if (_phase == Phase.Hold) Engage("got hit");
        }
        return HookResult.Continue;
    }

    HookResult OnDeath(EventPlayerDeath e, GameEventInfo info)
    {
        if (_phase is not (Phase.Hold or Phase.Fight) || e.Userid == null) return HookResult.Continue;
        if (_d.IsMe(e.Userid)) EndRep("lost");
        else if (_d.IsMe(e.Attacker)) EndRep("won", e.Headshot);
        else Restart(skip: false);  // he fell or the world killed him: no result, again
        return HookResult.Continue;
    }

    void EndRep(string result, bool headshot = false)
    {
        if (_d.Session is not { } session || _tally == null || Current is not { } s) return;
        var won = result == "won";
        if (won && _hits == 0)
        {
            _hits = 1;  // a one-shot kill that logged no hurt event
            _headHits = headshot ? 1 : 0;
        }
        var clean = won && _hits > 0 && _headHits == _hits && HeightKept(session);
        _d.Trace($"rep end: {result}, {_offDeg}° off, hits {_headHits}/{_hits} head");
        _d.Row(new Dictionary<string, object?>
        {
            ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["result"] = result, ["won"] = won,
            ["off_deg"] = _offDeg, ["height_off"] = _heightOff, ["side_off"] = _sideOff, ["match_deg"] = s.MatchDeg, ["hits"] = _hits, ["head_hits"] = _headHits,
            ["react_s"] = _firstHitAt is { } h && _seenAt is { } v ? Math.Round(h - v, 3) : null,
            ["secs"] = Math.Round(Server.CurrentTime - _repStart, 2), ["weapon"] = s.Me.Weapon, ["engage"] = _why,
        });
        _tally.Record(clean, _offDeg);
        Show(session, s, result, clean);
        Server.ExecuteCommand("bot_stop 1");
        if (_d.TimeUp() || _tally.Done(session.Laps))
        {
            Finish(_d.TimeUp() ? "timeup" : "complete");
            return;
        }
        _phase = Phase.Pause;
        Later(PauseS);
    }

    /// <summary>Height within the tolerance, or not judged (never seen past the grace, or off).</summary>
    bool HeightKept(Session session) => session.HeightTol <= 0 || _heightOff is not { } h || Math.Abs(h) <= session.HeightTol;

    void Restart(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _tally == null) return;
        Server.ExecuteCommand("bot_stop 1");
        if (skip) _tally.Skip();
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        if (_d.Session is not { } s || _tally == null) return;
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["reps"] = _tally.Reps, ["spots"] = s.Spots.Count });
    }

    string HudBody()
    {
        if (_tally == null || Current is not { } s) return "XhairReplay: no lost duels with a trace on this map yet";
        if (_phase == Phase.Done) return $"Session over · {_tally.Footer(0)}";
        return _tally.Line(s) + "\n" + _tally.Footer(_d.SecondsLeft());
    }
}
