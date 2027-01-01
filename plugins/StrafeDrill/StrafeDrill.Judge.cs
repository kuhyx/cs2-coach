// StrafeDrill's judging: how he stopped before his first shot, parking, the close pistol rule,
// and the rep's result row (session review picks 1797508443-0..6, kuhy 2026-12-17).
// A counter-strafe is told by his keys (review 1797518682-0): the speed rule alone called a
// release that slowed fast a counter (shots at 58 to 64 u/s), 39 % against 14.8 % in his key log.
// He only comes while you strafe, and a win from standing still is no clean win (1797518682-1:
// 29.6 % still first shots; still wins in 0.183 and 0.151 s lowered their spots' weight).
// Near misses (1797518682-2): how far over and how early a moving shot was (StrafeDrill.Miss.cs).
// The first bullet's place, told at long spots (1797518682-4, StrafeDrill.First.cs).
// A close pistol streak of moving fails: his speed trail, the bot held back (1797518682-5, StrafeDrill.Streak.cs).
// Every shot of the burst is judged; the row says which one moved (StrafeDrill.Burst.cs).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float HistS = 0.3f;      // speed kept this long before each shot
    const float CounterS = 0.15f;  // the other key pressed this recently: a counter-strafe
    const float TapGraceS = 0.05f; // ...while above the limit, or this soon after (a tick or two)
    const float TapS = 0.06f;      // close pistol: a shot this soon after moving is on the move
    const float ParkS = 1.5f;      // stood still this long once he was due: the rep is 'parked'
    const float PrefireS = 0.12f;  // a first hit faster than this is a memorized timing
    const float CleanS = 0.5f;     // a head win faster than this lowers the spot's weight
    const float RestV = 0.5f;      // a release under this (0 u/s on the HUD) stood still: no clean win

    readonly Queue<(float T, float V)> _hist = new();
    string? _stop;  // the first shot: counter, release, late (StrafeDrill.Late.cs), still, or moving
    string? _speedStop;  // the same by speed alone (the rule before 1797518682-0), for the row
    PlayerButtons _keys;  // A/D held at the last tick
    int _side;  // his way at the last tick above the limit: +1 left (A), -1 right (D)
    float? _fastAt, _tapAt;  // last above the limit; last press of the other key while that fast
    int _taps;
    double? _tapMs, _shownFastMs;  // ...; when he came, ms since you were above the limit
    float? _stillAt;  // first due while he stood still
    int _dmgDealt, _dmgTaken, _startHp = 100;
    int? _firstDmg;

    void ResetJudge(CCSPlayerController me, Spot s)
    {
        _hist.Clear();
        _stop = _speedStop = null;
        _keys = _testKeys = 0;
        _side = _taps = 0;
        _fastAt = _tapAt = _testStopAt = null;
        _tapMs = _shownFastMs = null;
        _stillAt = null;
        _walkOff = 0;
        _dmgDealt = _dmgTaken = 0;
        _firstDmg = _firstGroup = null;
        ResetMiss();
        ResetHold();
        ResetLate();
        ResetCue();  // the tick when he can shoot (StrafeDrill.Cue.cs)
        ResetHit();
        ResetToward();
        ResetCover(me, s);  // the walk-in bot out from behind cover (StrafeDrill.Cover.cs)
        _startHp = s.Me.Health > 0 ? s.Me.Health : 100;
    }

    /// <summary>His speed now, kept for the last HistS; and his A/D keys: a press of the key
    /// against his way while above the limit (or TapGraceS after) is a counter tap.</summary>
    float Sample(CCSPlayerController me, float limit, float now)
    {
        var v = Game.Speed(me);
        _hist.Enqueue((now, v));
        while (_hist.Count > 0 && now - _hist.Peek().T > HistS) _hist.Dequeue();
        if (v > limit) (_fastAt, _side) = (now, Way(me) >= 0 ? 1 : -1);
        var keys = _d.Test ? _testKeys : Keys(me);
        var other = WayKey(-_side);
        if ((keys & ~_keys & other) != 0 && now - _fastAt <= TapGraceS)
        {
            _tapAt = now;
            _taps++;
        }
        Cue(me, v, limit, now);  // StrafeDrill.Cue.cs
        KeyUp(keys, now);
        Hold(keys, now);  // when the counter key comes up (StrafeDrill.Hold.cs)
        _keys = keys;
        return v;
    }

    /// <summary>A, D, W and S as held now (the pawn's buttons).</summary>
    static PlayerButtons Keys(CCSPlayerController me) => me.Pawn.Value?.MovementServices is { } m
        ? (PlayerButtons)m.Buttons.ButtonStates[0] & (PlayerButtons.Moveleft | PlayerButtons.Moveright | PlayerButtons.Forward | PlayerButtons.Back) : 0;

    /// <summary>His speed to his left (A), units/s; to the right is negative.</summary>
    static float Sideways(CCSPlayerController me)
    {
        if (me.PlayerPawn.Value is not { AbsVelocity: { } v } pawn) return 0;
        var yaw = pawn.EyeAngles.Y * MathF.PI / 180f;
        return -v.X * MathF.Sin(yaw) + v.Y * MathF.Cos(yaw);
    }

    /// <summary>He was due and you were above the limit `ago` seconds back (at most HistS): he comes.</summary>
    void Appear(CCSPlayerController bot, Spot s, float ago)
    {
        if (TapHold(Server.CurrentTime)) return;  // a tap rep: a near wall in the crosshair (StrafeDrill.Taps.cs)
        _shownFastMs = Math.Round(ago * 1000);
        Show(bot, s);
    }

    /// <summary>He was due but stands still: the bot waits 0.2 s more; parked ParkS after he was
    /// first due, the rep fails. It counted only the ticks it ran, one every 0.2 s, so parked took
    /// 19 s and the rep timed out first. With no input at all since he is away, not parked
    /// (StrafeDrill.Away.cs).</summary>
    void Parked(float now)
    {
        _appearAt = now + 0.2f;
        if (now - (_stillAt ??= now) > ParkS && _inputAt >= _stillAt) EndRep("parked");
    }

    /// <summary>Moving: above the limit at the shot; still: not above it in the last HistS;
    /// counter: the other key tapped within CounterS before the shot; release: else, however fast
    /// he slowed. _speedStop: the old rule (counter: above the limit within CounterS).</summary>
    string StopKind(float limit, float speed, float now, bool only = false)
    {
        _tapMs = _tapAt is { } t ? Math.Round((now - t) * 1000) : null;
        HoldShot(now);  // held, lifted before the shot? (StrafeDrill.Hold.cs)
        LetGo(now);
        HowStopped();  // a real tap? (StrafeDrill.Released.cs)
        CueShot(now);
        ClickShot();  // a real tap? (StrafeDrill.Level.cs)
        _speedStop = speed > limit ? "moving" : LastFast(limit) is not { } f ? "still" : now - f <= CounterS ? "counter" : "release";
        return _speedStop is "moving" or "still" ? _speedStop : Late(Countered(now, only) ? "counter" : "release", now);
    }

    float? LastFast(float limit)
    {
        float? last = null;
        foreach (var (at, v) in _hist) if (v > limit) last = at;
        return last;
    }

    /// <summary>Close with a pistol: a first shot within TapS of moving is a shot on the move.</summary>
    bool TooSoon(Spot s, float now)
    {
        if (!s.ClosePistol || LastFast(s.Limit) is not { } f || now - f > TapS) return false;
        _stop = "moving";
        TooSoonBy(now - f);
        return true;
    }

    void EndRep(string result, bool headshot = false)
    {
        if (_d.Session is not { } session || _tally == null || Current is not { } s) return;
        var bot = _d.Bot();
        var react = _firstHitAt is { } h && (_seenAt ?? _shownAt) is { } w ? Math.Round(h - w, 3) : (double?)null;
        var prefire = react < PrefireS;
        if (result == "won") result = prefire ? "prefire" : _dmgTaken > 0 && _dmgTaken >= _startHp / 2 ? "trade" : "won";
        if (result == "timeout") result = Timeout();  // a hit bot was seen (StrafeDrill.Hit.cs)
        result = Unfinished(result);  // a first hit left the bot alive, no kill (StrafeDrill.Follow.cs)
        result = PeekReleased(s, result);  // a peeks spot: a release is no win (StrafeDrill.Peek.cs)
        result = Blocked(result);  // unseen, every trace to him blocked (StrafeDrill.Blocked.cs)
        var won = result == "won";
        _head ??= won ? headshot : null;
        bool? moving = _stop == "moving" ? true : _speed is { } v ? v > s.Limit : null;
        var (away, awayS) = Aways();  // its pauses (StrafeDrill.Away.cs)
        var stood = _stop == "still" || (_stop is "release" or "late" && _speed < RestV);  // holding an angle, no strafe
        var clean = won && _head == true && _wall != true && react < CleanS && !stood && FinishedFast;  // _head: the first hit's, a body-first win keeps its weight
        _d.Row(new Dictionary<string, object?>
        {
            ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["kind"] = Kind, ["result"] = result, ["won"] = won,
            ["speed"] = _speed is { } sp ? Math.Round(sp, 1) : null, ["limit"] = s.Limit, ["moving"] = moving,
            ["stop"] = _stop, ["speed_stop"] = _speedStop, ["tap_ms"] = _tapMs, ["taps"] = _taps,
            ["over"] = _over, ["early_ms"] = _earlyMs, ["up_ms"] = _upMs,
            ["hold_ms"] = _holdMs, ["lift_to_shot_ms"] = _liftMs, ["key_down_at_shot"] = _keyDown,
            ["react_s"] = react, ["prefire"] = prefire, ["head"] = _head, ["first_hit"] = FirstHit, ["long"] = s.Dist >= LongDist, ["clean"] = clean, ["shown_fast_ms"] = _shownFastMs,
            ["dmg_taken"] = _dmgTaken, ["dmg_dealt"] = _dmgDealt, ["first_hit_dmg"] = _firstDmg,
            ["saw"] = _seenAt != null, ["bot_hp_end"] = bot?.PlayerPawn.Value?.Health,
            ["bot_react_s"] = Math.Round(_tally.React(s), 3), ["weight"] = Math.Round(_tally.Weight(_tally.Current), 2),
            ["dist"] = s.Dist, ["seed"] = s.Seed, ["weapon"] = s.Me.Weapon, ["secs"] = Math.Round(Server.CurrentTime - _repStart, 2),
            ["away"] = away, ["away_s"] = awayS,
            ["streak"] = _tally.Streak, ["held_s"] = _heldS, ["trail"] = result == "moving" && s.ClosePistol ? _trail : null,
        }.Concat(BurstRow(s.Limit, result == "moving")).Concat(PeekRow(s)).Concat(ShownRow()).Concat(LateRow(result)).Concat(CueRow()).Concat(BigRow(result, moving)).Concat(FollowRow(result)).Concat(UnseenRow(result)).Concat(HitRow()).Concat(SprayRow(s, result)).Concat(TowardRow()).Concat(CoverRow()).Concat(TapRow(_stop == "counter" && moving == false)).Concat(RhythmRow()).Concat(GoalRow(_stop == "counter" && moving == false && !_tapRep)).ToDictionary(x => x.Key, x => x.Value));  // shot_speeds, moving_shot_n, burst_moving
        var bad = _wall != true && result is "lost" or "moving" or "parked" or "released" or "unfinished" or "timeout_alive" or "sprayed" && !BlindPark(result, s);  // timeout_unseen, blocked: no weight (StrafeDrill.Unseen.cs, .Blocked.cs)
        if (!TapRecord()) _tally.Record(new Outcome(moving, _stop == "counter" && moving == false, result == "parked", won, bad,
            clean, bad && s.ClosePistol, _stop is "release" or "late" && moving == false, _fwd, result is "timeout_unseen" or BlockedResult, result == BlockedResult));
        SpotUnseen();  // a spot unseen twice in a row was parked: its row, his console (StrafeDrill.Unseen.cs)
        ConsoleLine(s, result);  // StrafeDrill.Big.cs
        TestLeave(s);  // self-test: a close spot is left once held, or with no streak
        TestUnseenGo();  // self-test: then a plain spot unseen twice (StrafeDrill.Unseen.cs)
        TestTowardGo();  // self-test: then the bot off his crosshair, until one had its shot (StrafeDrill.TowardTest.cs)
        _d.Trace($"rep end: {result}, speed {_speed}, stop {_stop}, over {_over}, early {_earlyMs} ms, up {_upMs} ms, first hit {FirstHit}, dmg {_dmgDealt}/{_dmgTaken}, streak {_tally.Streak}, held {_heldS}");
        Server.ExecuteCommand("bot_stop 1");
        if (_d.TimeUp() || _tally.Done(LapsNow(session.Laps)) || TestWCapped() || GoalEnds)  // TestWCapped: StrafeDrill.TestSpeed.cs; GoalMet: the COUNTER target (StrafeDrill.Goal.cs)
        {
            Finish(_d.TimeUp() && !GoalMet ? "timeup" : "complete");
            return;
        }
        _phase = Phase.Pause;
        RhythmStart();  // two clicks before a tap rep (StrafeDrill.Rhythm.cs)
        Later(RestS);
    }

    /// <summary>The HUD's result sentence (BigRow flashes it through the pause): one word and one number (the plan, kuhy 2026-12-18: "I get easily
    /// confused"). A shot that only needed more of his stop says "EARLY 30 ms" (_earlyMs, StrafeDrill.Miss.cs): how much longer to
    /// wait; u/s over, the first bullet, prefire or trade stay in the row and the review.</summary>
    string Result(string result, bool? moving) => _speed is not { } x ? (result == "parked" ? "PARKED" : result == BlockedResult ? "BLOCKED" : "NO SHOT")
        : moving == true ? (_earlyMs is { } e ? $"EARLY {e:0} ms" : _over is { } o ? $"MOVING +{o:0} u/s" : "MOVING")
        : FastHud() is { } fast ? fast  // "FAST 3/10" (StrafeDrill.Level.cs)
        : _stop switch { "counter" => CounterHud(), "release" => "RELEASED", "late" => $"LATE {_lateMs:0} ms", _ => StillText() };
}
