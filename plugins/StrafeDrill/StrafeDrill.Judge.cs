// StrafeDrill's judging: how he stopped before his first shot, parking, the close pistol rule,
// and the rep's result row (session review picks 1797508443-0..6, kuhy 2026-12-17).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float HistS = 0.3f;      // speed kept this long before each shot
    const float CounterS = 0.15f;  // above the limit this recently: a counter-strafe
    const float TapS = 0.06f;      // close pistol: a shot this soon after moving is on the move
    const float ParkS = 1.5f;      // stood still this long once he was due: the rep is 'parked'
    const float PrefireS = 0.12f;  // a first hit faster than this is a memorized timing
    const float CleanS = 0.5f;     // a head win faster than this lowers the spot's weight

    readonly Queue<(float T, float V)> _hist = new();
    string? _stop;  // the first shot: counter, release, still, or moving
    float _stillS;
    int _dmgDealt, _dmgTaken, _startHp = 100;
    int? _firstDmg;

    void ResetJudge(CCSPlayerController me, Spot s)
    {
        _hist.Clear();
        _stop = null;
        _stillS = _walkOff = 0;
        _dmgDealt = _dmgTaken = 0;
        _firstDmg = null;
        _startHp = s.Me.Health > 0 ? s.Me.Health : 100;
    }

    /// <summary>His speed now, kept for the last HistS.</summary>
    float Sample(CCSPlayerController me, float now)
    {
        var v = Game.Speed(me);
        _hist.Enqueue((now, v));
        while (_hist.Count > 0 && now - _hist.Peek().T > HistS) _hist.Dequeue();
        return v;
    }

    /// <summary>He was due but stands still: the bot waits 0.2 s more; parked over ParkS, the rep fails.</summary>
    void Parked(float dt, float now)
    {
        _appearAt = now + 0.2f;
        if (_stillS == 0) _d.Flash("Keep strafing", 1f);
        if ((_stillS += dt) > ParkS) EndRep("parked");
    }

    /// <summary>Counter: above the limit within CounterS before the shot; release: only earlier in
    /// the HistS window; still: never; moving: above the limit at the shot.</summary>
    string StopKind(float limit, float speed, float now)
    {
        if (speed > limit) return "moving";
        return LastFast(limit) is not { } f ? "still" : now - f <= CounterS ? "counter" : "release";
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
        _d.Flash("tap, then shoot", 1.5f);
        return true;
    }

    void EndRep(string result, bool headshot = false)
    {
        if (_d.Session is not { } session || _tally == null || Current is not { } s) return;
        var bot = _d.Bot();
        var react = _firstHitAt is { } h && (_seenAt ?? _shownAt) is { } w ? Math.Round(h - w, 3) : (double?)null;
        var prefire = react < PrefireS;
        if (result == "won") result = prefire ? "prefire" : _dmgTaken > 0 && _dmgTaken >= _startHp / 2 ? "trade" : "won";
        if (result == "timeout") result = _seenAt == null ? "timeout_unseen" : "timeout_alive";
        var won = result == "won";
        _head ??= won ? headshot : null;
        bool? moving = _stop == "moving" ? true : _speed is { } v ? v > s.Limit : null;
        _d.Row(new Dictionary<string, object?>
        {
            ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["result"] = result, ["won"] = won,
            ["speed"] = _speed is { } sp ? Math.Round(sp, 1) : null, ["limit"] = s.Limit, ["moving"] = moving,
            ["stop"] = _stop, ["react_s"] = react, ["prefire"] = prefire, ["head"] = _head,
            ["dmg_taken"] = _dmgTaken, ["dmg_dealt"] = _dmgDealt, ["first_hit_dmg"] = _firstDmg,
            ["saw"] = _seenAt != null, ["bot_hp_end"] = bot?.PlayerPawn.Value?.Health,
            ["bot_react_s"] = Math.Round(_tally.React(s), 3), ["weight"] = Math.Round(_tally.Weight(_tally.Current), 2),
            ["dist"] = s.Dist, ["weapon"] = s.Me.Weapon, ["secs"] = Math.Round(Server.CurrentTime - _repStart, 2),
        });
        var bad = result is "lost" or "moving" or "parked" || result.StartsWith("timeout");
        _tally.Record(new Outcome(moving, _stop == "counter" && moving == false, result == "parked", won, bad,
            won && _head == true && react < CleanS, bad && s.ClosePistol, _stop == "release" && moving == false));
        _d.Trace($"rep end: {result}, speed {_speed}, stop {_stop}, dmg {_dmgDealt}/{_dmgTaken}");
        _d.Flash(Title(result) + " · " + Shot(moving), PauseS);
        Server.ExecuteCommand("bot_stop 1");
        if (_d.TimeUp() || _tally.Done(session.Laps))
        {
            Finish(_d.TimeUp() ? "timeup" : "complete");
            return;
        }
        _phase = Phase.Pause;
        Later(PauseS);
    }

    static string Title(string result) => result switch
    {
        "won" => "WON", "lost" => "LOST", "moving" => "FAILED", "parked" => "PARKED: keep strafing",
        "trade" => "TRADE: you took half your HP", "prefire" => "PREFIRE: wait to see him", _ => "Time",
    };

    string Shot(bool? moving) => _speed is not { } x ? "no shot" : $"shot at {x:0} u/s: " + (moving == true ? "MOVING" : _stop switch
    {
        "counter" => "COUNTER-STRAFED", "release" => "RELEASED, too slow: tap the other key", _ => "STILL: strafe, then stop",
    });
}
