// How long after letting go of his keys the first shot came, and how fast he still was (idea 1797710335-2,
// ports StrafeDrill's near-miss feedback, idea 1797518682-2; review 1797710335: up close on Underpass he
// lost 0-hit sprays at 41-58 u/s after releases of 52-102 ms, under the CZ's 81.6 limit, and was never told
// he was still slowing down). Plain numbers in, no game calls. Sample() every tick of a rep (his keys),
// Fire() at his first shot. "release_speed_ratio" = speed / limit on every row with a shot; Text() is the
// headline of a lost or spray_miss pistol rep whose first shot came with no key held and over ShowRatio of the
// limit: "58 u/s, 52 ms after letting go: wait for the stop".
using CounterStrikeSharp.API;

namespace PeekReplay;

public sealed class NearMiss
{
    public const double ShowRatio = 0.5;  // from this share of the limit at the shot on, he is told
    const PlayerButtons Moves = PlayerButtons.Forward | PlayerButtons.Back | PlayerButtons.Moveleft | PlayerButtons.Moveright;

    bool? _held;     // W/A/S/D held at the last tick (null: no tick yet this rep)
    float? _upAt;    // the last tick he let go of all of them
    float _speed;

    public double? Ratio { get; private set; }    // speed / limit at the first shot (null: no shot yet)
    public double? LetGoMs { get; private set; }  // ms from letting go to the first shot (null: a key still held, or never held)

    public void Reset() => (_held, _upAt, Ratio, LetGoMs) = (null, null, null, null);

    /// <summary>A tick: his keys; all of W/A/S/D let go after some held is the moment he let go.</summary>
    public void Sample(PlayerButtons keys, float now)
    {
        var held = (keys & Moves) != 0;
        if (_held == true && !held) _upAt = now;
        _held = held;
    }

    /// <summary>His first shot (once a rep): the ratio of its speed to the limit and the time since he let go.</summary>
    public void Fire(float speed, float limit, float now)
    {
        if (Ratio != null) return;
        _speed = speed;
        Ratio = limit > 0 ? speed / limit : 0;
        LetGoMs = _held == false && _upAt is { } u ? Math.Round((now - u) * 1000) : null;
    }

    /// <summary>The headline's words, null when he was not slow enough or had not let go.</summary>
    public string? Text() => Ratio >= ShowRatio && LetGoMs is { } ms ? $"{_speed:0} u/s, {ms:0} ms after letting go: wait for the stop" : null;

    /// <summary>The row's fields.</summary>
    public Dictionary<string, object?> Row() => new()
    {
        ["release_speed_ratio"] = Ratio is { } r ? Math.Round(r, 2) : null, ["letgo_ms"] = LetGoMs,
    };
}
