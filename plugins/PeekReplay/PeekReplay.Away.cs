// PeekReplay: a rep he is away from, and why a rep timed out (review 1797519465: a rep started
// while his Esc menu and scoreboard were open and timed out at 12 s with 0 hits, logged as a
// plain "timeout", like a duel he never showed for). The server can't see a menu, only what he
// sends. Before a rep: no key held and his view still for IdleS, or the scoreboard held
// (IN_SCORE), and the rep waits (HUD: PAUSED) for a movement key or a shot (mouse1). A timeout
// with no key, turn or shot in its last AfkS, or the scoreboard held, is "timeout_afk": not a
// try of the spot, the same spot again, left out of every count (coach.peekreplay.AWAY). AfkS is
// half a usual rep, not StrafeDrill's 3 s: holding an angle still is part of this drill. The other
// timeouts tell why (as XhairReplay): timeout_unseen (neither of them ever spotted the other),
// timeout_noshot (no shot from him), timeout_missed (shots, no hit), timeout_hit (hits, no kill).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float IdleS = 3f;        // before a rep: no input this long (or the scoreboard held): wait for him
    const float AfkS = 6f;         // a timeout with no input this long before it: he was away
    const float TurnDeg = 0.01f;   // his view turned more than this in a tick: input
    const float SettleS = 0.3f;    // after a teleport or respawn: his view's jump is no input
    const float TestAwayS = 1f;    // self-test: the bot playing me comes back after this long paused
    const string Afk = "timeout_afk";
    const PlayerButtons Back = PlayerButtons.Forward | PlayerButtons.Back | PlayerButtons.Moveleft
        | PlayerButtons.Moveright | PlayerButtons.Attack;  // what ends a pause

    float _inputAt, _pitch, _yaw, _settleUntil;  // his last input (server time); his view at the last tick
    float _awayFrom, _waitAt;      // paused: his last input before it; when the rep began to wait
    bool _board, _seen;            // the scoreboard held now; either of them spotted the other this rep
    int _shots;                    // his shots this rep
    string _awayWhy = "";          // idle or scoreboard
    readonly List<string> _aways = new();  // pauses before this rep, for its row
    double _awayS;
    PlayerButtons _testKeys;       // self-test: the keys the bot playing me "holds"
    int _testAway;                 // self-test: 0 the first rep plays away, 1 paused after it, 2 done

    /// <summary>Every tick: his keys; a key (not the scoreboard) or a turn of his view is input.</summary>
    PlayerButtons Watch(CCSPlayerController me, float now)
    {
        var keys = _d.Test ? _testKeys
            : me.Pawn.Value?.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] : 0;
        var turned = !_d.Test && Turned(me) && now >= _settleUntil;  // a bot's view is its AI's
        _board = (keys & PlayerButtons.Scoreboard) != 0;
        if ((keys & ~PlayerButtons.Scoreboard) != 0 || turned) _inputAt = now;
        StuckWatch(keys, turned, now);  // PeekReplay.Stuck.cs
        return keys;
    }

    bool Turned(CCSPlayerController me)
    {
        if (me.PlayerPawn.Value is not { } pawn) return false;
        var (p, y) = (pawn.EyeAngles.X, pawn.EyeAngles.Y);
        var turned = MathF.Abs(p - _pitch) > TurnDeg || MathF.Abs(y - _yaw) > TurnDeg;
        (_pitch, _yaw) = (p, y);
        return turned;
    }

    /// <summary>Before Place: true if he is away (the rep waits for him).</summary>
    bool Away(float now, float idle = IdleS)
    {
        if (!_board && now - _inputAt < idle) return false;
        _phase = Phase.Wait;
        _awayWhy = _board ? "scoreboard" : "idle";
        _awayFrom = _board ? now : _inputAt;
        _waitAt = now;
        _d.Trace($"away ({_awayWhy}, last input {now - _inputAt:0.0}s ago): the rep waits for a move or a shot");
        return true;
    }

    /// <summary>Paused, every tick: a movement key or a shot (scoreboard closed) starts the rep.</summary>
    void Waiting(PlayerButtons keys, float now)
    {
        if (_d.TimeUp())  // the session's minutes ran out while he was away
        {
            Finish("timeup");
            return;
        }
        if (_d.Test && now - _waitAt >= TestAwayS) _testKeys = PlayerButtons.Forward;  // back (next tick)
        if ((keys & Back) == 0 || _board) return;
        _aways.Add(_awayWhy);
        _awayS += now - _awayFrom;
        if (_testAway == 1) _testAway = 2;
        _d.Trace($"back after {now - _awayFrom:0.0}s ({_awayWhy}): the rep starts");
        _phase = Phase.Pause;
        Later(0.2f);
    }

    /// <summary>Why the rep timed out.</summary>
    string Timeout(float now) =>
        _board ? Afk : StuckTimeout() ?? (now - _inputAt >= AfkS ? Afk  // Stuck.cs
        : SlowTimeout(now) ?? (!_seen ? "timeout_unseen" : _shots == 0 ? "timeout_noshot" : _myHits == 0 ? "timeout_missed" : "timeout_hit"));  // Slow.cs

    /// <summary>A new rep (Place): his view jumps, he is there; the self-test's away rep is the first.</summary>
    void RepAway(float now)
    {
        _inputAt = now;
        _settleUntil = now + SettleS;
        _seen = false;
        _shots = 0;
        ResetStuck();  // PeekReplay.Stuck.cs
        if (!_d.Test) return;
        if (_testAway == 0 && _progress!.Tries.Sum() > 0) _testAway = 2;  // a hot reload: done before it
        _testKeys = _testAway == 0 ? 0 : PlayerButtons.Forward;
    }

    /// <summary>Self-test: the bot playing me is away this rep (no keys; the killer never engages).</summary>
    bool TestAfk => _d.Test && _testAway == 0;

    /// <summary>The row's away fields, then cleared for the next rep.</summary>
    (List<string>?, double?) Aways()
    {
        var r = _aways.Count > 0 ? (new List<string>(_aways), Math.Round(_awayS, 1)) : ((List<string>?)null, (double?)null);
        _aways.Clear();
        _awayS = 0;
        return r;
    }

    string AwayHud() => $"PAUSED ({(_awayWhy == "idle" ? "no input" : "scoreboard open")}): move (W/A/S/D) or click, the rep starts again";

    string Told(string result, bool? head, bool oneShot) => SwingTold(result) ?? PrepTold(result) ?? DryTold(result) ?? NadeTold(result) ?? OtherTold(result) ?? CheckTold(result)
        ?? UtilTold(result, head, oneShot)  // PeekReplay.UtilFirst.cs
        ?? CameTold(result)  // PeekReplay.Offset.cs
        ?? NearTold(result)  // PeekReplay.Near.cs, before the first bullet and the bias: still sliding at the shot beats them
        ?? EarlyTold(result)  // PeekReplay.Early.cs: a shot before the head showed beats the first bullet
        ?? FirstOffTold(result)  // PeekReplay.FirstOff.cs, before the bias: its own bullet wins
        ?? BiasTold(result, head, oneShot)  // PeekReplay.Bias.cs
        ?? result switch
    {
        WonMoving => MovingText(),
        WonExposed => ExposedText(),
        WonTrig => TriggerText(),  // PeekReplay.Trigger.cs
        "won" when HeldWon(result) is { } held => held,  // PeekReplay.Held.cs
        "won" => Swapped ? "WON, off the gun: not counted" : head == true ? "WON, head first" : oneShot ? "WON, one shot" : "WON, body first: not counted",
        "lost" => "LOST",
        SprayMiss => "BURST 2-3, then reset",
        PistolSpam => SpamText(),
        NoFollowup => FollowText(),
        HeldLoss => "CZ: tap, don't hold",
        WonSlow => LateText(),
        MovedBurst => BurstHead(),
        WonFollowup => FollowupText(),
        StayedAfterMiss => "MISSED: off the angle, re-peek elsewhere",
        Afk => "Away: this rep doesn't count",
        BotStuck => "Bot stuck, rep again",
        OffScript => OffText(),  // PeekReplay.Off.cs
        "timeout_unseen" => "Time: he never showed",
        "timeout_noshot" => "Time: you never shot",
        TimeoutSlow => SlowText(),  // PeekReplay.Slow.cs
        "timeout_missed" => "Time: shots, no hit",
        _ => "Time: hit, no kill",
    };
}
