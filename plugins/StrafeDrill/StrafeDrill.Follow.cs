// StrafeDrill scores the follow-up after a first hit that leaves the bot alive (review 1797772856: USP 56 twice
// on spot 26, the bot left on 44; P250 92 on spot 12, left on 8, he died; AK 35 on spot 15, left on 65; all
// scored the same as a miss, so the drill never pointed at the finish). The row logs "follow_need" (his first
// hit, its pellets too, left the bot alive), "first_hit_hp" (the bot's HP then), "follow_ms" (that hit to his
// next shot), "follow_hit" (that shot hit), "follow_speed" (his speed at it) and "finish_ms" (the hit to the
// kill). A rep that then ends with no kill, lost or timed out, is "unfinished": bad, +2 weight like a loss,
// and the HUD's one sentence is "FINISH <the bot's HP left>" (one word + one number, it replaces the result,
// no new line; the detail goes to his console). A kill within FinishS of the first hit is a clean kill as
// usual; a slower one is not clean. A shot on the move still ends the rep MOVING first (coach.strafefollow).
// Self-test: at the first plain A-D rep (no close pistol, peeks, seed or burst rep) whose first hit left
// the bot alive, the bot playing me dies right after its follow-up shot, so one rep ends "unfinished".
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace StrafeDrill;

public sealed partial class StrafeDrill
{
    const double FinishMs = 400;  // a needed finish this soon after the first hit: a clean kill as usual

    int _hitN, _followN;  // his shots at the first hit; the follow-up's number (0: none yet)
    int? _firstHp, _botHp;  // the bot's HP after the first hit's shot; after his last hit
    float? _followAt, _followSpeed;
    bool? _followHit;
    double? _finishMs;
    bool _testFollow, _testFollowed;  // self-test: this rep may end unfinished; one did

    bool NeedsFinish => _firstHp > 0;

    void ResetFollow(Spot s)
    {
        _hitN = _followN = 0;
        _firstHp = _botHp = null;
        _followAt = _followSpeed = null;
        _followHit = null;
        _finishMs = null;
        _testFollow = _d.Test && !_testFollowed && !s.ClosePistol && !s.CounterOnly && s.Seed == null && !_fwd && !_testBurst;
    }

    /// <summary>His hit on the bot (OnHurt, before _firstHitAt is set): `hp` left. A hit by the first hit's
    /// shot (a pellet) sets the HP it left; one by the follow-up shot makes it a hit.</summary>
    void FollowHurt(int hp, bool first)
    {
        _botHp = hp;
        if (first) _hitN = _shotSpeeds.Count;
        if (_followN == 0 && _shotSpeeds.Count == _hitN) _firstHp = hp;
        else if (_followN > 0 && _shotSpeeds.Count == _followN) _followHit = true;
    }

    /// <summary>His shot (OnFire, after BurstShot): the first one after a first hit that left the bot alive.</summary>
    void FollowShot(CCSPlayerController me, float speed)
    {
        if (_followN > 0 || !NeedsFinish || _shotSpeeds.Count <= _hitN) return;
        (_followN, _followAt, _followSpeed, _followHit) = (_shotSpeeds.Count, Server.CurrentTime, speed, false);
        if (!_testFollow) return;
        var rep = _repStart;
        AddTimer(0.05f, () =>
        {
            if (rep == _repStart && _phase == Phase.Fight && me.IsValid && me.PawnIsAlive) me.PlayerPawn.Value?.CommitSuicide(false, true);
        });
    }

    /// <summary>EndRep: no kill after a first hit that left the bot alive (a loss, a timeout) is "unfinished";
    /// a kill's time from the first hit is kept (finish_ms).</summary>
    string Unfinished(string result)
    {
        if (!NeedsFinish || _firstHitAt is not { } h) return result;
        if (result is "won" or "prefire" or "trade") _finishMs = Math.Round((Server.CurrentTime - h) * 1000);
        return _botHp > 0 && (result == "lost" || result.StartsWith("timeout")) ? "unfinished" : result;
    }

    /// <summary>No needed finish, or one within FinishMs: a win may still be clean.</summary>
    bool FinishedFast => _finishMs is null or <= FinishMs;

    /// <summary>The HUD's sentence for an unfinished rep (BigRow); null: the usual result.</summary>
    string? FinishHud(string result) => result == "unfinished" ? $"FINISH {_botHp}" : null;

    /// <summary>His console's follow-up detail (ConsoleLine).</summary>
    string FollowText() => !NeedsFinish ? "" : _followAt is not { } f ? $", bot left on {_firstHp}, no follow-up"
        : $", follow-up {(f - _firstHitAt) * 1000:0} ms {(_followHit == true ? "hit" : "missed")} at {_followSpeed:0} u/s";

    IEnumerable<KeyValuePair<string, object?>> FollowRow(string result)
    {
        if (_testFollow && result == "unfinished") _testFollowed = true;
        var row = new Dictionary<string, object?>
        {
            ["follow_need"] = NeedsFinish, ["first_hit_hp"] = _firstHp, ["finish_hp"] = result == "unfinished" ? _botHp : null,
            ["follow_ms"] = _followAt - _firstHitAt is { } ms ? Math.Round(ms * 1000) : null,
            ["follow_hit"] = _followHit, ["follow_speed"] = _followSpeed is { } v ? Math.Round(v, 1) : null, ["finish_ms"] = _finishMs,
        };
        if (_d.Test) row["test_follow"] = _testFollow;
        return row;
    }
}
