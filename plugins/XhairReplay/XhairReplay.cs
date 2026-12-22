// XhairReplay: crosshair placement at the spots where you lost duels, on a local server.
//
// The coach writes csgo/xhairreplay/session.json (coach.xhairreplay: map, spots, minutes).
// Each rep: you start 1.5 s before the killer opened fire in the match, where you stood
// then, looking where you looked, with your gun at 1 HP, no armor (Game.Fragile). You stand frozen
// there until the match's gun is out, and the rep's clock starts only then (XhairReplay.Draw.cs). A bot stands where the
// killer stood at that moment, looking where he looked, and holds still. When you first see
// his head (line-of-sight traces from your eye, Sight.cs), the plugin takes how far your crosshair is from his head,
// in degrees. Then he fights back after the killer's own reaction time (or once you shoot),
// counted from when your gun can fire (a slow draw, like the CZ75's, is not held against you);
// react_s, his first hit, counts from first sight or the gun out, whichever is later.
// Crosshair height is judged then too, no earlier than the spot's grace into the rep (a rep starts
// with the match's view: 0.5 s, up to 1.3 s for a big turn), every tick from then on: his crosshair
// out of the band (Aim.Band: the session's height_tol units or 1 degree at his distance, the wider;
// an AWP's or Scout's reaching 24 units further down the body) for 0.15 s on end ends the rep as
// FAILED (result "height"), and so does his view more than 15 degrees to the side ("angle"), on
// every spot; in the band once, it is kept. A spot he was more than 30
// degrees off in the match is about the angle: the bot waits a second there before it may fight. On his
// head (2.5 degrees) for 0.4 s with no shot fails it as "slow"; a time out says why: never seen,
// no shot, or missed. Once seen, his head out of sight 1 s after his first shot ends the rep as
// missed, 2 s with no shot as no shot; 6 s past contact is the cap (idea 1797519772-6). A bot
// seen on the rep's first tick takes its degrees off at the grace ("start_visible": the match's
// start view, left out of the median). Seen in its first 0.1 s, the rep tests a flick, not
// placement (kind "flick"): its grace is 0.25 s plus 1 s per 120 degrees his view starts off the
// head, never less than the spot's.
// A kill in more than 3 shots, or whose first hit was not on the head, is no win: "won_spray",
// a loss for the spot's weight, on an orange board (idea 1797519772-4).
// The rep ends when one of you dies or after a timeout; the next spot comes up on its own, drawn
// by weakness (Model.cs Tally: his wins over the spot's last 10 reps; 5 in a row retire it).
// After 11 min of that, up to 3 test laps of run_len different spots drawn evenly (TestLap.cs,
// idea 1797519772-5): only a clean lap counts for the gate; the HUD says TEST.
// He leaves mid-rep (a crash): no result; the rep starts again when he is back, and a new
// session after a crash starts at the crashed one's spot (start_spot).
//
// One JSON line per rep in csgo/xhairreplay/results.jsonl, written as the rep ends;
// coach.xhairreplay scores it (median degrees off, clean test laps: every rep won with every hit
// on the head, height and angle kept; every spot's wins). XhairReplay.Judge.cs: the tick's judging.
// After each rep, until the next starts, a picture in front of his view shows what went wrong,
// with no words (Picture.cs): the bot's head, the height band, his crosshair when height was
// judged, an arrow to the head, the match's miss, and won or lost.
// A spot under 30 % won over its last 6 reps shows a faint line at the bot's head height for the
// first 0.5 s of its next 3 reps, off once 2 of its last 3 are won (Hint.cs, idea 1797519772-7).
// No shooting between reps: his weapons held safe outside reps (XhairReplay.Safety.cs, idea 1797519772-8).
// F6 (css_xhair_again) restarts the rep, F7 (css_xhair_next) skips the spot.
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace XhairReplay;

public sealed partial class XhairReplay : BasePlugin
{
    public override string ModuleName => "XhairReplay";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Crosshair placement where you lost duels: degrees off his head at first sight";

    const float RepExtraS = 6f;     // a rep may run this long after contact (out of sight: Aim.Dead)
    const float PauseS = 2.5f;      // between reps: the result stays on screen
    const float HeadZ = 64f;        // a standing player's head over his feet
    const float AngleDelayS = 1f;   // an angle spot: the bot fights no sooner than this into the rep
    const int HitgroupHead = 1;

    enum Phase { Idle, Draw, Hold, Fight, Pause, Done, Afk }

    Drill<Session> _d = null!;
    Tally? _tally;
    Phase _phase = Phase.Idle;
    float _repStart;
    float? _seenAt, _engageAt, _firstHitAt;
    float? _offDeg, _heightOff, _sideOff;
    float? _sideU, _ground;  // when height was judged: crosshair right of the head, his distance
    Board? _view;            // his view on the last tick he was alive: the picture hangs there
    string _why = "", _note = "";
    string _played = "";     // the HUD line of the spot just played, for the pause
    int _hits, _headHits, _shots;
    bool _pendingStart;

    public override void Unload(bool hotReload)
    {
        _d?.Unloaded();  // its state for the new build: Keep.cs
        Thaw();
        Marks.Clear();  // a reload: Marks.cs
    }

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[] { "bot_join_team T", "bot_quota_mode normal", "bot_difficulty 3", "bot_kick", "bot_chatter off", "bot_quota 1", "bot_stop 1" },
            NoSession = "XhairReplay: no crosshair session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _tally = _d.Session is { } s ? new Tally(s.Spots, s.RunLen, s.StartSpot,
                    elapsed: () => s.Minutes * 60 - _d.SecondsLeft(), testAfterS: s.TestAfterS, testLaps: s.TestLaps) : null;
                if (_tally != null && _d.Kept<Tally.Saved>() is { } k) _tally.Load(k);
                _phase = Phase.Idle;
                _safety = new Safety();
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
        if (_d.ChatHeld(StartRep)) return;  // he just chatted: the rep waits for a movement key (DrillCore ChatHud.cs)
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
        _idleRow = _safety.Take(me);  // the pause's idle clicks, before his fresh gun (XhairReplay.Safety.cs)
        Game.Equip(me, Game.Fragile(s.Me));
        ChooseSide(s);  // killer or decoy (XhairReplay.Decoy.cs)
        var src = BotSide(s);
        Game.Equip(bot, _d.Test ? src : Game.Sturdy(src));  // 100 HP, 100 armor (self-test: as in the match)
        Game.Place(me, s.Me);
        Game.Place(bot, src);
        _seenAt = _engageAt = _firstHitAt = _offDeg = _heightOff = _sideOff = _sideU = _ground = null;
        _seenT = _onAt = _fireAt = _onDeg = _lastSeenAt = _shotAt = _outSince = _engagedT = null;
        _startVisible = false;
        _startOff = null;
        _firstHead = null;
        _grace = s.Grace;
        _spottedHidden = 0;
        _view = null;
        Marks.Clear();
        HideHint();
        PlaceInit();  // a stuck spot's placement rep (XhairReplay.Place.cs)
        _hint = _tally!.Hinted;  // the head-height line once the clock starts (XhairReplay.Hint.cs)
        _hits = _headHits = _shots = 0;
        _burst = new();
        _why = _note = "";
        _d.Started ??= DrillKit.Now();
        BeginDraw(me);  // the clock starts once his gun is out (XhairReplay.Draw.cs)
        AddTimer(0.1f, () =>
        {
            if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Me.Weapon}");
            if (bot.IsValid) bot.ExecuteClientCommandFromServer($"use {src.Weapon}");
        });
    }

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartRep, TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>The picture for the pause (Picture.cs), where he was looking.</summary>
    void Show(Session session, Spot s, string result, bool clean)
    {
        if (_view is not { } v) return;
        var ok = HeightKept(session) && Math.Abs(_sideOff ?? 0) <= 3f;
        Picture.Draw(v, result, clean, _heightOff, _sideU, _ground, s.MatchDeg, session.HeightTol > 0 ? Band(session) : null, ok);
    }

    void Arm(float at, string why)
    {
        if (_engageAt != null || Current is not { } s) return;
        _engageAt = Math.Max(Math.Max(at, GunReady() + s.ReactS), s.Angle ? _repStart + AngleDelayS : 0);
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
        Released(why);  // XhairReplay.Void.cs
    }

    /// <summary>His shots in a live rep only (a shot while loading or between reps is no rep's);
    /// the first once his crosshair is on the head ends the trigger time.</summary>
    HookResult OnFire(EventWeaponFire e, GameEventInfo info)
    {
        IdleFire(e);
        if (_phase is not (Phase.Hold or Phase.Fight) || !_d.IsMe(e.Userid) || e.Weapon.Contains("knife") || Current is not { } s)
            return HookResult.Continue;
        if (NoScope()) { EndRep("noscope"); return HookResult.Continue; }  // XhairReplay.Scope.cs
        var now = Server.CurrentTime;
        _shots++;
        _shotAt ??= now;
        if (_onAt is { } on && _fireAt == null && now >= on) _fireAt = now;
        BurstShot(now, s);  // XhairReplay.Burst.cs: a held spray at range ends the rep
        if (_phase == Phase.Hold) Arm(now + s.ReactS, "heard you");
        return HookResult.Continue;
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        if (_phase is not (Phase.Hold or Phase.Fight)) return HookResult.Continue;
        if (_d.IsMe(e.Attacker) && _d.IsBot(e.Userid))
        {
            _hits++;
            if (e.Hitgroup == HitgroupHead) _headHits++;
            _firstHead ??= e.Hitgroup == HitgroupHead;
            _firstHitAt ??= Server.CurrentTime;
            if (_phase == Phase.Hold) Engage("got hit");
        }
        return HookResult.Continue;
    }

    HookResult OnDeath(EventPlayerDeath e, GameEventInfo info)
    {
        if (_phase is not (Phase.Hold or Phase.Fight) || e.Userid == null) return HookResult.Continue;
        if (_d.IsMe(e.Userid)) EndRep(VoidRep() ? "void" : "lost");  // XhairReplay.Void.cs
        else if (_d.IsMe(e.Attacker)) EndRep("won", e.Headshot);
        else Restart(skip: false);  // he fell or the world killed him: no result, again
        return HookResult.Continue;
    }

    void Restart(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _tally == null) return;
        RepOver();
        Thaw();
        if (skip) _tally.Skip();
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        if (_d.Session is not { } s || _tally == null) return;
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["reps"] = _tally.Reps, ["spots"] = s.Spots.Count, ["idle"] = _safety.Total });
    }

    string HudBody()
    {
        if (_tally == null || Current is not { } s) return "XhairReplay: no lost duels with a trace on this map yet";
        if (_phase == Phase.Done) return $"Session over · {_tally.Footer(0)}";
        if (_phase == Phase.Afk) return AwayHud();  // XhairReplay.Away.cs
        var note = (_phase == Phase.Pause && _note != "" ? _note + "\n" : "") + IdleHud();
        var line = _phase == Phase.Pause && _played != "" ? _played : _tally.Line(s, PlaceHud());
        return note + line + "\n" + _tally.Footer(_d.SecondsLeft());
    }
}
