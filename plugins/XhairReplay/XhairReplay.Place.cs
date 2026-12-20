// XhairReplay: a place rep (idea 1797606364-2, which reps: Place.cs). Once his gun is out he stays
// frozen (he can still look around) and the bot stands frozen at its spot, never engaged, so it
// can't shoot. The rep's clock starts only after he has held his crosshair in the band (height, and
// his view within SideTol of the head sideways, a sniper's through the scope) for HoldS; the normal
// rep follows at once, from the view he placed (the start view is not put back). "place_s" logs the
// seconds from the gun out until he first held it in the band (the cap PlaceCapS: the rep runs
// anyway). HUD: the spot's bias line reads "PLACE: crosshair on his head, hold 0.5 s" meanwhile.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    bool _place, _placing;           // this rep is a place rep; its wait began (the gun is out)
    float _placeFrom;                // when the wait began
    float? _heldAt, _placeS;         // since when his crosshair has been in the band; place_s

    /// <summary>A rep's start: a place rep if its spot is stuck (never in a test lap).</summary>
    void PlaceInit()
    {
        _place = _tally!.Placing;
        _placing = false;
        _heldAt = _placeS = null;
    }

    /// <summary>A tick of the draw's end: true while he has not yet held it in the band.</summary>
    bool PlaceWait(CCSPlayerController me, Spot s, float now)
    {
        if (!_place) return false;
        if (!_placing)
        {
            _placing = true;
            _placeFrom = now;
            ScopeIn(me, s);
            _d.Trace("place rep: hold the crosshair in the band");
        }
        ScopeTick(me);
        var waited = now - _placeFrom;
        if (waited < Places.CapS)
        {
            if (!InBand(me, s)) _heldAt = null;
            else _heldAt ??= now;
            if (_heldAt is not { } at || now - at < Places.HoldS) return true;
        }
        _placeS = (float)Math.Round(_heldAt is { } h ? h - _placeFrom : waited, 2);
        _d.Trace($"place rep: in the band after {_placeS}s, the clock starts");
        _sideOff = _sideU = _ground = null;  // Judge's side effects: the rep's own judging starts clean
        return false;
    }

    /// <summary>His crosshair is in the band over the bot's head, facing him (the self-test's bot: always).</summary>
    bool InBand(CCSPlayerController me, Spot s)
    {
        if (_d.Test) return true;
        if (_d.Bot() is not { } bot || !Scoped() || Judge(me, bot) is not { } h || _d.Session is not { } ss) return false;
        var (lo, hi) = Aim.Band(ss.HeightTol, _ground, s.Me.Weapon);
        return h >= lo && h <= hi && Math.Abs(_sideOff ?? 0) <= Aim.SideTol;
    }

    /// <summary>The row's place fields.</summary>
    IEnumerable<KeyValuePair<string, object?>> PlaceRow()
    {
        yield return new("place", _place);
        yield return new("place_s", _placeS);
    }

    /// <summary>The rule's count of this rep, before the tally moves on to the next spot.</summary>
    void PlaceDone(Session session, bool kept)
    {
        var judged = _heightOff is { } h && _tally!.Test.Lap == 0;
        _tally!.Place.Played(_tally.Current, _place, kept && _heightOff != null,
            judged ? _heightOff : null, judged ? Places.Side(_heightOff!.Value, Band(session)) : null,
            _tally.Test.Lap == 0 ? _sideOff : null, _tally.Test.Lap == 0 && !_startVisible ? _offDeg : null);  // PlaceSide.cs
        if (PlaceSide.Bias(_tally.Place.Save()[_tally.Current].Side) is { Length: > 0 } side)
            _d.Console($"this spot: avg {side} of his head, face him");  // the side bias: his console, not the HUD (one sentence)
    }

    /// <summary>The instruction line's second line while he places, in place of the bias readout.</summary>
    string? PlaceHud() => _phase == Phase.Draw && _place ? $"PLACE: crosshair on his head, hold {Places.HoldS:0.0} s" : null;
}
