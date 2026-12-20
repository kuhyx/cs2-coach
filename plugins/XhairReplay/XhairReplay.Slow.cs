// XhairReplay: a "slow" rep says why (idea 1797606364-3; review 1797606364: 29 "slow" reps, 10 on one
// spot with the P250, and the row could not tell "still moving" from "stopped and waited"). Every
// tick of a rep samples his ground speed; when his crosshair first comes onto the head (_onAt) the
// row gets "speed_on" (u/s then) and "stopped_ms" (how long his speed had been under the gun's
// accurate speed, 34 % of its top speed, up to then; null while he was still over it). A "slow"
// rep's result text names the one: "still moving: stop earlier" or "stopped 258 ms, on his head:
// click". That text replaces the old "on his head 0.4s, no shot: shoot": no new HUD line.
// The coach reports the median stopped_ms per spot (coach.xhairslow). Every row also logs "moving_on"
// (idea 1797771641-1): over the limit on his head and no clean win (coach.xhairmoving).
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    const float StillFrac = 0.34f, StillDefaultTop = 230f;
    // units/s, as coach.duelmath.MAX_SPEED (a test compares them)
    static readonly Dictionary<string, float> TopSpeed = new()
    {
        ["ak47"] = 215, ["m4a1"] = 225, ["m4a1_silencer"] = 225, ["galilar"] = 215, ["famas"] = 220, ["sg556"] = 210,
        ["aug"] = 220, ["awp"] = 200, ["ssg08"] = 230, ["g3sg1"] = 215, ["scar20"] = 215, ["deagle"] = 230,
        ["revolver"] = 220, ["glock"] = 240, ["usp_silencer"] = 240, ["hkp2000"] = 240, ["p250"] = 240,
        ["fiveseven"] = 240, ["tec9"] = 240, ["cz75a"] = 240, ["elite"] = 240, ["mp9"] = 240, ["mac10"] = 240,
        ["mp7"] = 220, ["mp5sd"] = 235, ["ump45"] = 230, ["p90"] = 230, ["bizon"] = 240, ["nova"] = 220,
        ["xm1014"] = 215, ["mag7"] = 225, ["sawedoff"] = 210, ["m249"] = 195, ["negev"] = 150,
    };

    float _stillRep = -1, _speedNow, _stillLimit = StillFrac * StillDefaultTop;
    float? _stillSince;             // his speed under the limit since then (null: over it)
    float? _speedOn, _stoppedMs;    // at _onAt: his speed; ms he had been under the limit

    /// <summary>His speed under which this gun shoots accurately, u/s.</summary>
    static float AccurateSpeed(string weapon) =>
        StillFrac * (TopSpeed.TryGetValue(weapon.Replace("weapon_", ""), out var top) ? top : StillDefaultTop);

    /// <summary>One tick of a rep: his speed, and since when it has been under the limit.</summary>
    void StillTick(CCSPlayerController me, Spot s, float now)
    {
        if (_stillRep != _repStart)
        {
            _stillRep = _repStart;
            _stillSince = _speedOn = _stoppedMs = null;
            _stillLimit = AccurateSpeed(s.Me.Weapon);
        }
        _speedNow = Game.Speed(me);
        if (_speedNow > _stillLimit) _stillSince = null;
        else _stillSince ??= now;
    }

    /// <summary>His crosshair came onto the head at `on`: his speed and how long he had been stopped.</summary>
    void OnHead(float on)
    {
        _speedOn = _speedNow;
        _stoppedMs = _stillSince is { } st ? MathF.Max(0f, on - st) * 1000f : null;
    }

    /// <summary>The "slow" rep's result text: why no shot.</summary>
    string SlowNote() => _speedOn > _stillLimit ? "still moving: stop earlier"
        : $"stopped {_stoppedMs ?? 0:0} ms, on his head: click";

    /// <summary>Over the gun's accurate speed as his crosshair came onto the head, and no clean win
    /// (idea 1797771641-1: he swung through the head; coach.xhairmoving).</summary>
    bool MovingOn(bool clean) => _speedOn > _stillLimit && !clean;

    bool _movingOn;  // this rep's moving_on, kept for its result sentence

    /// <summary>The rep's one result sentence when he swung through the head (null: he didn't).</summary>
    string? MovingSentence() => _movingOn ? $"MOVING {_speedOn:0} u/s ON HIS HEAD: stop before he shows" : null;

    Dictionary<string, object?> SlowRow(bool clean)
    {
        _movingOn = MovingOn(clean);
        return new()
        {
            ["speed_on"] = _speedOn is { } v ? Math.Round(v, 1) : null,
            ["stopped_ms"] = _stoppedMs is { } m ? Math.Round(m) : null,
            ["still_limit"] = Math.Round(_stillLimit, 1),
            ["moving_on"] = _movingOn,
        };
    }
}
