// A long swing is no even peek (review 1797757861: spot 2 needs a 226 u walk to the green ring, his view starts
// 46-54 deg off; he saw the killer only at 1.53-1.94 s against a 0.4 s react timed from the cue: 0/3 at full speed,
// 6 reps never seeing him, 2 first shots at 1.73-1.74 s before any sight). On a spot whose swing point
// (TradeDrill.Swing.cs) is over LongU away, the killer holds (bot_stop 1) until the first tick he is spotted by him
// (saw_s, TradeDrill.Late.cs Watch) and fights his ReactS after that, not after the cue; the trade window grows by
// swing_u / PerU s. A rep there with no kill (lost, lost_hit, missed_*) whose first shot came over BlindS before he
// saw the killer, or never saw him, ends "blind_fire", flashed "Shot before you saw him: walk, then shoot"; a
// missed_unseen with him never over StillU from his spot ends "no_swing", flashed "Never swung: walk to the green
// ring on TRADE!". Each in place of the result line (the HUD budget), no stop line under it; both are misses for the
// ladder, tries and hints (Model.cs Progress.Record). A trade stays a trade (the spotted flag lags a prefire). Every
// rep row logs "moved_u" (his farthest from his spot in the fight, 2D), "fight_s" (cue to the killer's fight; null
// none), "trade_s" (its window) and "from_sight" (a long swing: the window's extra time); coach.tradesight.
// Review 1797711430 (spot 2, slow killer): he killed him 0.11-0.47 s after saw_s, because 1 s from the cue had run out
// before he saw him. Now EVERY rep's clock starts at mutual sight, the later of saw_s (or TurnS after los_s, Seen.cs) and the
// killer's own head trace to him (Seen.HeadVisible the other way; no trace: his sight alone), and the killer fires no
// sooner than ReactS after it. The row logs "killer_first_shot_s" (cue to the killer's first weapon_fire; null none);
// the self-test checks it on stage 0 (coach.tradekiller). No new HUD line: only the killer's clock moves.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float LongU = 100f;    // a swing point farther than this: the killer's clock from his first sight
    const float PerU = 250f;     // the trade window's extra second per this many units of swing
    const float StillU = 50f;    // a missed_unseen never this far from his spot: no_swing
    const float BlindS = 0.1f;   // a first shot this long before his first sight: blind
    const string NoSwing = "no_swing", BlindFire = "blind_fire";

    bool _fromSight, _clockOn, _staged;
    float _movedU;
    float? _fightS, _killerShotS;

    /// <summary>The current spot's swing point is over LongU away.</summary>
    bool LongSwing => _look is { Los: false, U: > LongU };

    /// <summary>The rep's trade window: the session's, longer on a long swing.</summary>
    float Window(Session ses) => ses.TradeS + (_fromSight ? MathF.Round(_look.U!.Value) / PerU : 0f);

    /// <summary>A new rep (ResetLate).</summary>
    void ResetSight() => (_fromSight, _clockOn, _staged, _movedU, _fightS, _killerShotS) = (false, false, false, 0f, null, null);

    /// <summary>At the cue: the killer fights ReactS after mutual sight (Watched); the staged miss never starts it.</summary>
    void React(bool staged)
    {
        (_fromSight, _staged) = (LongSwing, staged);
        if (staged) Fight();
    }

    /// <summary>The killer's clock: ReactS on, the bots fight (bot_stop 0), not on the self-test's staged miss.</summary>
    void Fight()
    {
        _clockOn = true;
        var cue = _cueT;
        AddTimer(HoldS(), () =>  // ReactS (Master.cs)
        {
            if (_phase != Phase.Live || _staged || _cueT != cue) return;
            (_fight, _fightS) = (true, SinceCue());
            Server.ExecuteCommand("bot_stop 0");
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>Live, each tick (Watch): his farthest from his spot; mutual sight starts the killer's clock.</summary>
    void Watched()
    {
        if (Current?.Me.Pos is { Length: 3 } p && _d.Me()?.PlayerPawn.Value?.AbsOrigin is { } o)
            _movedU = MathF.Max(_movedU, MathF.Sqrt((o.X - p[0]) * (o.X - p[0]) + (o.Y - p[1]) * (o.Y - p[1])));
        if (!_clockOn && ClockDue && KillerSees()) Fight();  // Seen.cs
    }

    /// <summary>The killer's head trace reaches him (no trace on the server: yes, his sight alone then starts it).</summary>
    bool KillerSees() => _d.Me() is not { } me || Killer() is not { } k || (Seen.HeadVisible(k, me) ?? true);

    /// <summary>The killer's weapon_fire while live: the first one's time (OnFire).</summary>
    void NoteKillerShot(CCSPlayerController? who)
    {
        if (IsKiller(who)) _killerShotS ??= SinceCue();
    }

    /// <summary>A first shot over BlindS before his first sight, or with none.</summary>
    public static bool Blind(float? shotS, float? sawS) => shotS is { } f && !(sawS <= f + BlindS);

    /// <summary>A rep he never had the killer on screen in, the line open: missed_unseen, the lost one too (Seen.cs).
    /// Else a long swing's rep with no kill: blind_fire, no_swing, else as it was.</summary>
    string Sight(string result)
    {
        if (Unturned && (result == "lost" || result.StartsWith("missed"))) return "missed_unseen";
        if (!_fromSight || !(result is "lost" or LostHit || result.StartsWith("missed"))) return result;
        return Blind(_shotS, _sawS) ? BlindFire : result == "missed_unseen" && _movedU < StillU ? NoSwing : result;
    }

    /// <summary>The flash's result line for a miss: no_swing, blind_fire, else "LATE 5.0".</summary>
    string SightText(string result) => result switch
    {
        NoSwing => "Never swung: walk to the green ring",
        BlindFire => "Shot before you saw him: walk, then shoot",
        _ => Word("LATE", WindowS),  // Words.cs
    };

    /// <summary>The row's sight fields (LateFields).</summary>
    Dictionary<string, object?> SightFields() => new()
    {
        ["moved_u"] = MathF.Round(_movedU), ["fight_s"] = _fightS, ["killer_first_shot_s"] = _killerShotS, ["from_sight"] = _fromSight,
        ["trade_s"] = _d.Session is { } ses ? MathF.Round(Window(ses), 2) : null,
    };
}
