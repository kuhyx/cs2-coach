// When the counter key came up (idea 1798650748-3). In review 1798650748 every tap-and-click shot came late, and why was in
// no row: he lets go of the counter key first and clicks after. By his key log, 15 real taps of that session: held a
// median 88 ms, clicked a median 220 ms (161 to 262) after lifting, never with the key still down. tap_ms alone (tap
// to shot) can't tell a key held too long from a late click after a short tap.
// The row of a first shot after a real tap (PeekCounter, StrafeDrill.Peek.cs) has "hold_ms" (tap to key up),
// "lift_to_shot_ms" (key up to shot; the two add up to tap_ms) and "key_down_at_shot"; still down at the shot: true and no
// ms. All three are null without a real tap, or once the key is the one he runs with (held till he was over the limit the
// other way): a change of direction would read as a long hold. His console says "held 88 ms, clicked 161 ms after
// lifting"; the HUD's sentence stays as it was. coach/strafehold.py gives the review the share and checks the self-test's.
// Times are ticks (15.6 ms). The shot's event may come before its tick's Sample, so the shot looks at the keys itself.
using CounterStrikeSharp.API;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    float? _holdTap, _holdUpAt;  // the tap (_tapAt) followed; when its key came up
    PlayerButtons _holdKey;      // ...its key
    double? _holdMs, _liftMs;
    bool? _keyDown;              // the first shot: that key still down (null: no real tap)

    void ResetHold()
    {
        _holdTap = _holdUpAt = null;
        _holdMs = _liftMs = null;
        _keyDown = null;
    }

    /// <summary>Every tick: a new tap's key, then the first tick it is no longer held.</summary>
    void Hold(PlayerButtons keys, float now)
    {
        if (_tapAt != _holdTap) (_holdTap, _holdKey, _holdUpAt) = (_tapAt, WayKey(-_side), null);
        else if (_holdTap != null && _holdUpAt == null && (keys & _holdKey) == 0) _holdUpAt = now;
    }

    /// <summary>StopKind, the first shot: the three fields.</summary>
    void HoldShot(float now)
    {
        Hold(_d.Test ? _testKeys : _d.Me() is { } me ? Keys(me) : _keys, now);
        if (_holdTap is not { } tap || !PeekCounter() || _holdKey == WayKey(_side)) return;
        _keyDown = _holdUpAt == null;
        _testDowned |= _keyDown == true;
        if (_holdUpAt is not { } up) return;
        _holdMs = Math.Round((up - tap) * 1000);
        _liftMs = Math.Round((now - up) * 1000);
    }

    /// <summary>His console line's part.</summary>
    string HoldText() => _keyDown switch
    {
        true => ", clicked with the counter key still down",
        false => $", held {_holdMs:0} ms, clicked {_liftMs:0} ms after lifting",
        null => "",
    };

    bool _testDowned;  // self-test: one shot came with the key still down

    /// <summary>Self-test: how long the bot playing me holds its tap. In the opening's second, tapping go, from its
    /// second rep on, over the click (TestTapFireS after the tap), until one shot came with the key down.</summary>
    float TestHoldS => _d.Test && _tapRep && !_testDowned && _tally is { TapRetried: true, TapReps: > 0 } ? 1f : TestTapS;
}
