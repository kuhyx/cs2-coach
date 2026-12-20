// XhairReplay's judging on each tick and the rep's result row (session review picks
// 1797509004-0..4 and 1797509079-0..5, kuhy 2026-12-17): the height and angle at the spot's
// grace, degrees off at first sight (at the grace when he was in view from the start), the
// trigger time (on his head to the shot), why a rep timed out. "Seen" is his eye's line of sight
// to the head (Sight.cs, idea 1797519772-0), the radar's Game.Spotted only where there is no trace.
// "On his head" is the head plus a hair at his distance (Aim.OnDeg, idea 1797519772-1), not 2.5°.
// Seen within Aim.FlickS of the start: a flick rep (kind "flick", idea 1797519772-2), its grace
// Aim.FlickGrace from how far off he starts; the coach keeps it out of the spot check, the median.
// The view more than Aim.SideTol to the side at the grace fails every spot as "angle", height
// spots too; react_s counts from first sight or his gun out, the later (idea 1797519772-3).
// A kill is "won" in Aim.SprayShots shots or fewer, the first hit on his head, or one sniper
// shot (Aim.OneShot); else "won_spray", a loss (idea 1797519772-4).
// Seen once, his head out of sight Aim.HiddenShotS after a shot ends the rep "timeout_missed",
// Aim.HiddenNoShotS with no shot "timeout_noshot"; RepExtraS caps the rest (idea 1797519772-6).
// "sprayed": a burst of over 3 shots at range ends it (Burst.cs, idea 1797606364-4), "burst_max".
// "hint": the rep showed the head-height line (Hint.cs, idea 1797519772-7).
// Height and side are judged from the grace on, each tick, not at one instant (kuhy, 2026-12-18:
// "sometimes I fail by just moving, or when I am not moving at all"): in the band once, kept;
// out of it Aim.OutS on end, failed, with a note that says how far and which way. The band is
// Aim.Band: the session's units or 1 degree at his distance, the wider; a sniper's reaches lower.
// "idle", "idle_fired", "idle_armed": the pause before it (Safety.cs, idea 1797519772-8).
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    const float SlowS = 0.4f;   // on his head (seen, within Aim.OnDeg) this long with no shot: "slow"

    float? _seenT, _onAt, _fireAt;  // first sight (s into the rep); on his head; the first shot after
    float? _onDeg;                  // how close counts as on his head, at his distance then
    bool _startVisible;             // in view on the rep's first ticks, before the grace
    float? _startOff;               // a flick rep (seen within Aim.FlickS): degrees off his head then
    float _grace;                   // this rep's grace: the spot's, longer for a big flick
    bool? _firstHead;               // his first hit on the bot was on the head; null: no hit yet
    int _spottedHidden;             // ticks the radar had him seen while his head was out of sight
    string _sight = "trace";        // what said seen: "trace", or "spotted" where there is none
    float? _lastSeenAt, _shotAt;    // his head last in sight; his first shot (the dead clock)
    float? _outSince;               // judging: his crosshair out of the band since then (null: not out)

    /// <summary>The dead clock (idea 1797519772-6): seconds his head has been out of sight, from
    /// the later of the last sight and his first shot; null while never seen.</summary>
    float? Hidden(float now) => _lastSeenAt is { } ls ? now - Math.Max(ls, _shotAt ?? ls) : null;

    /// <summary>His head in my sight now: the line-of-sight traces, else the radar's spotting.
    /// Counts the ticks the two disagree (spotted, head not visible) for the rep's row.</summary>
    bool Sees(CCSPlayerController me, CCSPlayerController bot, float t)
    {
        var spotted = Game.Spotted(bot, me);
        if (Sight.HeadVisible(me, bot) is not { } visible)
        {
            if (_sight != "spotted") _d.Trace("no line-of-sight trace on this server: seen is the radar's spotting");
            _sight = "spotted";
            return spotted;
        }
        if (spotted && !visible && _spottedHidden++ == 0) _d.Trace($"spotted_not_visible at {t:0.00}s: the radar sees him, his head is out of sight");
        return visible;
    }

    void OnTick()
    {
        if (_phase is Phase.Pause or Phase.Idle or Phase.Done) Unarmed();
        if (Away()) return;  // Away.cs
        if (_phase is not (Phase.Draw or Phase.Hold or Phase.Fight) || Current is not { } s) return;
        var now = Server.CurrentTime;
        var t = now - _repStart;
        var me = _d.Me();
        if (me == null)
        {
            _d.Trace("he left mid-rep: no result, the rep starts again when he is back");
            RepOver();  // XhairReplay.Safety.cs
            _phase = Phase.Pause;
            return;
        }
        if (_phase == Phase.Draw)
        {
            Drawing(me, s);
            return;
        }
        if (t > s.Lead + RepExtraS)
        {
            EndRep(_seenAt == null ? "timeout_unseen" : _shots == 0 ? "timeout_noshot" : "timeout_missed");
            return;
        }
        StillTick(me, s, now);
        var bot = _d.Bot();
        if (bot == null) return;
        if (me.PawnIsAlive && me.PlayerPawn.Value is { AbsOrigin: { } o } mp)
            _view = new Board(new Vector3(o.X, o.Y, o.Z + (mp.ViewOffset?.Z ?? HeadZ)), mp.EyeAngles.X, mp.EyeAngles.Y);
        ScopeTick(me);
        var sees = Sees(me, bot, t);
        if (_seenAt == null && sees)
        {
            _seenAt = now;
            _seenT = t;
            _startVisible = t < s.Grace;
            if (!_startVisible) _offDeg = OffDeg(me, bot);
            if (t < Aim.FlickS && (_startOff = OffDeg(me, bot)) is { } so) _grace = Aim.FlickGrace(s.Grace, so);
            _d.Trace($"first sight at {t:0.00}s: {_offDeg}° off (match {s.MatchDeg}°){(_startVisible ? ", in view from the start" : "")}" +
                     (_startOff is { } f ? $", a flick from {f}°, grace {_grace:0.00}s" : ""));
        }
        if (sees) _lastSeenAt = now;
        if (Hidden(now) is { } hid && Aim.Dead(_shots, hid) is { } dead)
        {
            _d.Trace($"head out of sight {hid:0.00}s at {t:0.00}s, {_shots} shots: {dead}");
            EndRep(dead);
            return;
        }
        if (_startVisible && _offDeg == null && t >= _grace) _offDeg = OffDeg(me, bot);
        if (_seenAt != null && _heightOff == null && t >= _grace && Scoped() && Judge(me, bot) is { } h)
        {
            var sideOk = Math.Abs(_sideOff ?? 0) <= Aim.SideTol;
            var band = _d.Session is { HeightTol: > 0 } ss ? Aim.Band(ss.HeightTol, _ground, s.Me.Weapon) : ((float, float)?)null;
            var heightOk = band is not (var lo, var hi) || (h >= lo && h <= hi);
            if (_d.Test || (sideOk && heightOk))
            {
                _heightOff = h;  // in the band (or a test lap's bot): kept
                _d.Trace($"judged at {t:0.00}s: height {h}u, side {_sideOff}° (band {band}){(_outSince is { } os ? $", in after {now - os:0.00}s out" : "")}");
            }
            else if ((_outSince ??= now) is var since && now - since >= Aim.OutS)
            {
                _heightOff = h;  // out of the band OutS on end: failed
                _d.Trace($"judged at {t:0.00}s: height {h}u, side {_sideOff}° (band {band}), out since {since - _repStart:0.00}s");
                _note = Aim.Why(h, _sideOff ?? 0, band);
                EndRep(sideOk ? "height" : "angle");
                return;
            }
        }
        if (_fireAt == null && !sees) _onAt = null;  // the 'slow' clock runs only while his head is in sight
        if (sees && _onAt == null && OffDeg(me, bot) is { } off && (_onDeg = OnDeg(me, bot)) is { } od && off < od)
        {
            _onAt = Math.Max(now, GunReady());
            OnHead(_onAt.Value);
        }
        if (!_d.Test && _onAt is { } on && _fireAt == null && now - on > SlowS)
        {
            _note = SlowNote();  // XhairReplay.Slow.cs: moving or hesitating
            EndRep("slow");
            return;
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

    /// <summary>Degrees off the head's middle that still count as on it, at my eye's distance to
    /// his head now: the head plus a hair (Aim.OnDeg).</summary>
    static float? OnDeg(CCSPlayerController me, CCSPlayerController bot)
    {
        var mp = me.PlayerPawn.Value;
        var bp = bot.PlayerPawn.Value;
        if (mp?.AbsOrigin is not { } o || bp?.AbsOrigin is not { } b) return null;
        var eye = new Vector3(o.X, o.Y, o.Z + (mp.ViewOffset?.Z ?? HeadZ));
        return Aim.OnDeg(Vector3.Distance(eye, new Vector3(b.X, b.Y, b.Z + HeadZ)));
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

    void EndRep(string result, bool headshot = false)
    {
        if (_d.Session is not { } session || _tally == null || Current is not { } s) return;
        if (result == "won" && _hits == 0)
        {
            _hits = 1;  // a one-shot kill that logged no hurt event
            _headHits = headshot ? 1 : 0;
            _firstHead = headshot;
        }
        result = Aim.Kill(result, _shots, _firstHead, s.Me.Weapon);
        var won = result == "won";
        if (result == "won_spray") _note = $"{_shots} shots, first hit {(_firstHead == true ? "head" : "body")}: a spray kill is no win";
        var kept = HeightKept(session);
        var clean = won && Aim.AllHead(_hits, _headHits, _shots, s.Me.Weapon) && kept;
        _d.Trace($"rep end: {result}, {_offDeg}° off, hits {_headHits}/{_hits} head");
        var row = new Dictionary<string, object?>
        {
            ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["result"] = result, ["won"] = won,
            ["off_deg"] = _offDeg, ["height_off"] = _heightOff, ["side_off"] = _sideOff, ["match_deg"] = s.MatchDeg, ["hits"] = _hits, ["head_hits"] = _headHits,
            ["react_s"] = _firstHitAt is { } h && _seenAt is { } v ? Math.Round(h - Math.Max(v, _gunAt ?? v), 3) : null,
            ["draw_s"] = _drawS is { } ds ? Math.Round(ds, 2) : null,
            ["secs"] = Math.Round(Server.CurrentTime - _repStart, 2), ["weapon"] = s.Me.Weapon, ["engage"] = _why,
            ["kind"] = _startOff != null ? "flick" : s.Angle ? "angle" : "height", ["grace"] = Math.Round(_grace, 2),
            ["start_off"] = _startOff,
            ["seen_t"] = _seenT is { } st ? Math.Round(st, 2) : null, ["start_visible"] = _startVisible,
            ["trigger_s"] = _fireAt is { } f && _onAt is { } on ? Math.Round(f - on, 3) : null,
            ["on_deg"] = _onDeg is { } od ? Math.Round(od, 2) : null,
            ["shots"] = _shots, ["first_head"] = _firstHead, ["run_len"] = session.RunLen, ["sight"] = _sight,
            ["spotted_not_visible"] = Math.Round(_spottedHidden * Server.TickInterval, 2),
            ["hidden_s"] = Hidden(Server.CurrentTime) is { } hs ? Math.Round(hs, 2) : null,
            ["hint"] = _hint,
            ["tol_lo"] = _heightOff != null ? Math.Round(Band(session).Lo, 1) : null,  // the band it was judged by
            ["tol_hi"] = _heightOff != null ? Math.Round(Band(session).Hi, 1) : null,
            ["ground"] = _ground is { } gd ? Math.Round(gd) : null,
        };
        foreach (var (key, val) in _tally.Test.Row()) row[key] = val;  // a test lap's (TestLap.cs)
        foreach (var (key, val) in _fromRow) row[key] = val;  // which way in (XhairReplay.Decoy.cs)
        foreach (var (key, val) in SlowRow()) row[key] = val;  // XhairReplay.Slow.cs
        foreach (var (key, val) in _idleRow) row[key] = val;  // the pause before it (XhairReplay.Safety.cs)
        foreach (var (key, val) in ScopeRow(result)) row[key] = val;  // XhairReplay.Scope.cs
        foreach (var (key, val) in BurstRow()) row[key] = val;  // XhairReplay.Burst.cs
        foreach (var (key, val) in PlaceRow()) row[key] = val;  // XhairReplay.Place.cs
        foreach (var (key, val) in AwayRow()) row[key] = val;
        _d.Row(row);
        var played = _tally.Current;
        _played = _tally.Line(s);  // the pause's HUD tells this spot, not the next one
        PlaceDone(session, kept);  // XhairReplay.Place.cs
        _tally.Record(won, clean, kept, _startVisible ? null : _offDeg, _heightOff, _hint);
        HideHint();
        if (_note == "") _note = _tally.Bias(played);
        _note = (_note + HintNote()).Trim('\n');
        Show(session, s, result, clean);
        RepOver();  // XhairReplay.Safety.cs: his weapons held from this tick
        if (_d.TimeUp() || _tally.Done(session.Laps))
        {
            Finish(_d.TimeUp() ? "timeup" : "complete");
            return;
        }
        _phase = Phase.Pause;
        Later(PauseS);
    }

    /// <summary>Height within the tolerance and his view within SideTol of the head sideways, or
    /// not judged (never seen past the grace, or off).</summary>
    bool HeightKept(Session session) => _heightOff is not { } h
        || ((session.HeightTol <= 0 || (Band(session) is var (lo, hi) && h >= lo && h <= hi)) && Math.Abs(_sideOff ?? 0) <= Aim.SideTol);

    /// <summary>This rep's height band, at the distance it was judged at.</summary>
    (float Lo, float Hi) Band(Session session) => Aim.Band(session.HeightTol, _ground, Current?.Me.Weapon ?? "");
}
