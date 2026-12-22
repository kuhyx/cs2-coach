// How he stopped for his first shot, and whether that shot was on the move. Plain numbers in, no game
// calls, so any duel drill can use it: PeekReplay (PeekReplay.Stop.cs), and TradeDrill can link this
// file as PeekReplay links XhairReplay/Sight.cs. Sample() every tick of a rep (his velocity, view yaw and
// keys), Fire() at his first shot.
// The class: moving (over the gun's accurate speed, its "limit", at the shot), counter (a press of a key
// against his way while over the limit, or TapGraceS after, at most CounterS before his last tick over it:
// the tap belongs to the last stop, however long he aimed after it, idea 1797867216-0), still (else, not
// over it in the HistS before), release (else: he let go and slid). Any of W/A/S/D. StopS: from the last
// tick over the limit to the shot (counter and release only). Review 1797867216: his key log had 9
// counter-strafed first shots in 17, the rows 1: the tap had to be within CounterS of the SHOT, so tap,
// stop, aim 0.15 s or more, shoot was a release (a still after 0.3 s). Moving again without a tap is
// still a release: the last tick over the limit moves on, away from the tap. RuleOk replays both on
// every row ("stop_rule_ok", coach.firststop), so each drill that links this file tests it in its e2e.
// Moving, idea 1797597201-0 (review 1797597201: 30.4 % of his first shots moving, 1.3 % counter-strafed,
// and every head-first win cleared a spot, so the drill paid lucky moving one-taps at 1 HP): a moving
// shot, or a release fired under ReleaseMinS after his speed fell under the limit. A win opened by
// one doesn't count ("won_moving").
using CounterStrikeSharp.API;

namespace PeekReplay;

public sealed class FirstStop
{
    public const float HistS = 0.3f;        // over the limit within this before the shot: he was moving in
    public const float CounterS = 0.15f;    // a counter tap this soon before his last tick over the limit: counter-strafed
    public const float TapGraceS = 0.05f;   // ...pressed while over the limit, or this soon after (a tick or two)
    public const float ReleaseMinS = 0.08f; // a release shot sooner than this after the stop: still moving
    const PlayerButtons Moves = PlayerButtons.Forward | PlayerButtons.Back | PlayerButtons.Moveleft | PlayerButtons.Moveright;

    float? _fastAt, _tapAt;              // last tick over the limit; last counter tap
    PlayerButtons _moveKeys, _against;   // W/A/S/D held at the last tick; the keys against his way then

    public float? Speed { get; private set; }  // his speed at the first shot (null: no shot yet)
    public float Limit { get; private set; }
    public string? Class { get; private set; } // counter, release, still or moving
    public float? StopS { get; private set; }  // the stop to the shot, seconds (counter and release)

    /// <summary>The first shot was on the move: moving, or a release too soon after the stop.</summary>
    public bool Moving => Class == "moving" || Class == "release" && StopS < ReleaseMinS;

    public void Reset()
    {
        _fastAt = _tapAt = Speed = StopS = null;
        Class = null;
        _moveKeys = _against = 0;
    }

    /// <summary>A tick: over the limit, which keys go against his way; a fresh press of one of them
    /// then (or TapGraceS after) is a counter tap.</summary>
    public void Sample(float vx, float vy, float yaw, PlayerButtons keys, float limit, float now)
    {
        if (MathF.Sqrt(vx * vx + vy * vy) > limit)
        {
            _fastAt = now;
            _against = Against(vx, vy, yaw, limit / 2);
        }
        var moves = keys & Moves;
        if ((moves & ~_moveKeys & _against) != 0 && now - _fastAt <= TapGraceS) _tapAt = now;
        _moveKeys = moves;
    }

    /// <summary>His first shot: its speed, class and stop time. False if he had fired already.</summary>
    public bool Fire(float speed, float limit, float now)
    {
        if (Speed != null) return false;
        (Speed, Limit) = (speed, limit);
        Class = speed > limit ? "moving" : _fastAt - _tapAt <= CounterS ? "counter"
            : _fastAt is not { } f || now - f > HistS ? "still" : "release";
        StopS = Class is "counter" or "release" ? now - _fastAt : null;
        return true;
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

    /// <summary>A row's stop fields: "moving" is over the limit, "stop_ms" the stop to the shot.</summary>
    public Dictionary<string, object?> Row() => new()
    {
        ["speed"] = Speed is { } v ? Math.Round(v, 1) : null, ["limit"] = Limit,
        ["moving"] = Speed is { } x ? x > Limit : null, ["stop"] = Class,
        ["stop_ms"] = StopS is { } s ? (int)MathF.Round(s * 1000) : null, ["stop_rule_ok"] = RuleOk,
    };

    /// <summary>The rule on made-up ticks (limit 100, going forward at 250 u/s): S tapped at the last fast
    /// tick, the shot 0.4 s after the stop is counter; moving again with no tap, then a shot, is release;
    /// no tap and a shot 0.4 s after the stop is still.</summary>
    static readonly bool RuleOk = Replay(true) == "counter" && Replay(false) == "still" && Again() == "release";

    static string? Replay(bool tap)
    {
        var f = new FirstStop();
        f.Sample(250, 0, 0, PlayerButtons.Forward, 100, 0f);
        f.Sample(250, 0, 0, tap ? PlayerButtons.Back : 0, 100, 0.1f);
        f.Sample(0, 0, 0, 0, 100, 0.15f);
        f.Fire(0, 100, 0.5f);
        return f.Class;
    }

    static string? Again()
    {
        var f = new FirstStop();
        f.Sample(250, 0, 0, PlayerButtons.Forward, 100, 0f);
        f.Sample(250, 0, 0, PlayerButtons.Back, 100, 0.1f);
        f.Sample(0, 0, 0, 0, 100, 0.15f);
        f.Sample(250, 0, 0, PlayerButtons.Forward, 100, 0.4f);
        f.Sample(0, 0, 0, 0, 100, 0.45f);
        f.Fire(0, 100, 0.6f);
        return f.Class;
    }

    /// <summary>Why the shot was on the move, for a HUD line: "142 u/s" (a late release says its own ms, PeekReplay.Stop.cs).</summary>
    public string Why() => $"{Speed:0} u/s";
}
