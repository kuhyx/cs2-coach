// PeekReplay: how he stopped for his first shot, idea 1797519465-5 (review 1797519465: his key log
// said 46.7 % release stops and 10 % moving, but nothing tied that to the reps, so nobody could tell
// whether the CZ loss or the body-first wins came from sliding stops). As StrafeDrill: his speed at
// his first shot of the rep, against the gun's accurate speed (the spot's "limit", coach.peekreplay.limit),
// and how he stopped: moving (over the limit at the shot), still (not over it in the HistS before),
// counter (a press of a key against his way while over the limit, or TapGraceS after, within CounterS
// before the shot), release (else: he let go and slid). Any of W/A/S/D: a peek is not only A-D.
// A moving first shot can't be head first: its win doesn't clear the spot ("WON, moving: not counted").
// Self-test: until one is won, a rep's bot playing me is pushed sideways at TestPushV until its first
// shot, which is so on the move; that rep's first hit is told head (TestHead), so the e2e sees a
// head-first win on the move not counted.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float HistS = 0.3f;        // over the limit within this before the shot: he was moving in
    const float CounterS = 0.15f;    // a counter tap this recently before the shot: counter-strafed
    const float TapGraceS = 0.05f;   // ...pressed while over the limit, or this soon after (a tick or two)
    const float DefaultLimit = 78.2f;  // 230 u/s * 0.34: a gun coach.analyze does not list
    const float TestPushV = 250f;    // self-test: the pushed rep's sideways speed
    const PlayerButtons Moves = PlayerButtons.Forward | PlayerButtons.Back | PlayerButtons.Moveleft | PlayerButtons.Moveright;

    float? _speed, _fastAt, _tapAt;  // his speed at the first shot; last over the limit; last counter tap
    string? _stop;                   // the first shot: counter, release, still or moving
    PlayerButtons _moveKeys, _against;  // W/A/S/D held at the last tick; the keys against his way then
    bool _testPush, _testMoved;      // self-test: this rep is pushed; a pushed rep was won

    static float Limit(Spot s) => s.Limit > 0 ? s.Limit : DefaultLimit;
    bool Moving => _stop == "moving";

    void ResetStop()
    {
        _speed = _fastAt = _tapAt = null;
        _stop = null;
        _moveKeys = _against = 0;
        _testPush = _d.Test && !TestAfk && !_testMoved;
    }

    /// <summary>Every tick of a rep: over the limit, which keys go against his way; a fresh press of
    /// one of them then (or TapGraceS after) is a counter tap.</summary>
    void Sample(CCSPlayerController me, Spot s, PlayerButtons keys, float now)
    {
        if (_testPush && _speed == null && _phase == Phase.Fight) Push(me);
        if (me.PlayerPawn.Value is not { AbsVelocity: { } v } pawn) return;
        var limit = Limit(s);
        if (MathF.Sqrt(v.X * v.X + v.Y * v.Y) > limit)
        {
            _fastAt = now;
            _against = Against(v.X, v.Y, pawn.EyeAngles.Y, limit / 2);
        }
        var moves = keys & Moves;
        if ((moves & ~_moveKeys & _against) != 0 && now - _fastAt <= TapGraceS) _tapAt = now;
        _moveKeys = moves;
    }

    /// <summary>The keys that slow a pawn moving at (vx, vy) looking at `yaw`: S while it goes forward,
    /// D while it goes left, and so on (a part slower than `min` is no way).</summary>
    public static PlayerButtons Against(float vx, float vy, float yaw, float min)
    {
        var r = yaw * MathF.PI / 180f;
        var fwd = vx * MathF.Cos(r) + vy * MathF.Sin(r);
        var left = -vx * MathF.Sin(r) + vy * MathF.Cos(r);
        PlayerButtons k = 0;
        if (fwd > min) k |= PlayerButtons.Back;
        if (fwd < -min) k |= PlayerButtons.Forward;
        if (left > min) k |= PlayerButtons.Moveright;
        if (left < -min) k |= PlayerButtons.Moveleft;
        return k;
    }

    /// <summary>His first shot of the rep: his speed and how he stopped.</summary>
    void FirstShot(CCSPlayerController me, Spot s, float now)
    {
        if (_speed != null) return;
        var v = Game.Speed(me);
        _speed = v;
        _stop = v > Limit(s) ? "moving" : _fastAt is not { } f || now - f > HistS ? "still"
            : now - _tapAt <= CounterS ? "counter" : "release";
        _d.Trace($"first shot at {v:0} u/s (limit {Limit(s)}): {_stop}");
    }

    /// <summary>Self-test: the bot playing me pushed sideways, so its first shot is on the move.</summary>
    void Push(CCSPlayerController me)
    {
        if (me.PlayerPawn.Value is not { } pawn) return;
        var r = (pawn.EyeAngles.Y + 90f) * MathF.PI / 180f;
        Game.Push(me, TestPushV * MathF.Cos(r), TestPushV * MathF.Sin(r));
    }

    /// <summary>The row's stop fields.</summary>
    Dictionary<string, object?> StopRow(Spot s) => new()
    {
        ["speed"] = _speed is { } v ? Math.Round(v, 1) : null, ["limit"] = Limit(s),
        ["moving"] = _speed is { } x ? x > Limit(s) : null, ["stop"] = _stop,
    };

    /// <summary>The flash's second line: his first shot's speed and stop.</summary>
    string StopText() => _speed is not { } v ? "" : $"\nfirst shot at {v:0} u/s: " + _stop switch
    {
        "moving" => "MOVING", "counter" => "counter-strafed", "release" => "released (sliding stop)", _ => "standing still",
    };
}
