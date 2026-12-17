// StrafeDrill's near-miss feedback (review 1797518682-2): three Bombsite A fails were just over
// the limit (75, 83.6 and 88.6 against 73.1), and "FAILED: MOVING" did not tell him he was only
// a few ms early. A moving shot says how far over the limit he was and, by how fast he was
// slowing in the last ticks, how early he fired; a release says how long after letting go of
// his key he shot.
using CounterStrikeSharp.API;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const float RateS = 0.03f;      // his slowing is read over at least this long before the shot
    const double EarlyMaxMs = 300;  // more than this early: he was not stopping, no estimate

    float? _upAt;  // he let go of the key of his way (A while going left, D while going right)
    double? _over, _earlyMs, _upMs;

    void ResetMiss()
    {
        _upAt = null;
        _over = _earlyMs = _upMs = null;
    }

    /// <summary>Every tick, before _keys takes the new keys: the key of his way let go.</summary>
    void KeyUp(PlayerButtons keys, float now)
    {
        var way = _side > 0 ? PlayerButtons.Moveleft : PlayerButtons.Moveright;
        if (_side != 0 && (_keys & ~keys & way) != 0) _upAt = now;
    }

    /// <summary>The first shot: ms since he let go of his key (null while he still holds it).</summary>
    void LetGo(float now)
    {
        var way = _side > 0 ? PlayerButtons.Moveleft : PlayerButtons.Moveright;
        _upMs = _upAt is { } u && (_keys & way) == 0 ? Math.Round((now - u) * 1000) : null;
    }

    /// <summary>A shot above the limit: over by how much, and how many ms of his slowing in the
    /// last ticks it would have taken to get under it (null if he was not slowing).</summary>
    void Missed(float limit, float speed, float now)
    {
        _over = Math.Round(speed - limit, 1);
        var rate = Slowing(speed, now);
        var ms = rate > 0 ? (speed - limit) / rate * 1000 : double.MaxValue;
        _earlyMs = ms <= EarlyMaxMs ? Math.Round(Math.Max(1, ms)) : null;
    }

    /// <summary>Close pistol (TooSoon): under the limit, `since` s after moving, TapS needed.</summary>
    void TooSoonBy(float since) => _earlyMs = Math.Round(Math.Max(1, (TapS - since) * 1000));

    /// <summary>u/s per second he lost from the last sample at least RateS old (or the oldest) to now.</summary>
    float Slowing(float speed, float now)
    {
        (float T, float V)? from = null;
        foreach (var h in _hist)
            if (now - h.T >= RateS || (from == null && now > h.T)) from = h;
        return from is { } f ? (f.V - speed) / (now - f.T) : 0;
    }

    /// <summary>The flash after MOVING or for a release.</summary>
    string MissText() => (_over, _earlyMs) switch
    {
        ({ } o, { } e) => $", over by {o:0.#} u/s, about {e:0} ms early: shoot a beat later",
        ({ } o, null) => $", over by {o:0.#} u/s: you were not stopping, stop, then shoot",
        (null, { } e) => $" (close pistol), about {e:0} ms early: tap, then shoot a beat later",
        _ => "",
    };

    string Released() => _upMs is { } u
        ? $"RELEASED {u:0} ms after letting go: tap the other key, then shoot"
        : "RELEASED: tap the other key, then shoot";
}
