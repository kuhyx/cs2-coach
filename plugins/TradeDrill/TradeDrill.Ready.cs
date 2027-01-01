// The first rep waits for him (review 1797609176: rep 1 started 5 s after he joined, the MATCH START
// banner and "kuhy is joining the Counter-Terrorists" still on screen and no key held; the cue came
// 1.19 s in and the rep was missed_unseen). Until a rep has run since he joined (or the plugin loaded;
// a hot reload goes straight on), StartRep places everyone and the rep waits: the HUD says
// "Ready: move to start" until his first input after the spawn (a key, not the scoreboard, or his
// view turned after SettleS), then ReadyS more, and only then the rep's clock starts and its cue is
// drawn (1-2.5 s, cue_s as ever). That rep's row logs "ready_s": its spawn to its clock's start
// (coach.tradeready checks it). The intro settings the idea named (mp_team_intro_time 0, mp_warmup_end,
// a 60 min mp_roundtime) already run for every drill (DrillKit.ServerCommands, before BotCommands);
// the MATCH START banner cannot be hidden server-side (3e7402f).
// Self-test: the bot playing him stands still (bot_stop 1), so it "presses" forward TestInputS in.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float ReadyS = 1.5f;      // after his first input: this long, then the rep's clock
    const float SettleS = 0.3f;     // after the spawn and teleport: his view's jump is no input
    const float TurnDeg = 0.01f;    // his view turned more than this in a tick: input
    const float TestInputS = 0.5f;  // self-test: the bot playing him gives input this long after its spawn

    bool _playing, _waiting;        // a rep has run since he joined; this rep waits for his input
    float _spawnAt, _pitch, _yaw;   // this rep's spawn; his view at the last tick
    float? _inputAt;                // his first input in the wait
    double? _readyS;                // the waited rep's row: its spawn to its clock's start

    void LoadReady(bool hotReload)
    {
        _playing = hotReload;
        RegisterEventHandler<EventPlayerConnectFull>((e, _) =>
        {
            if (e.Userid is { IsBot: false, IsHLTV: false }) _playing = false;
            return HookResult.Continue;
        });
    }

    /// <summary>StartRep, everyone placed: the rep's clock and cue, or (none run yet) the wait for him.</summary>
    void Arm(float now)
    {
        _spawnAt = now;
        ResetGun();  // TradeDrill.Gun.cs
        (_waiting, _inputAt, _readyS) = (!_playing, null, null);
        if (_waiting) _d.Trace("first rep: waits for his input");
        else Clock(now);
    }

    void Clock(float now)
    {
        _repStart = now;
        _cueAt = now + CueMinS + (float)_rng.NextDouble() * (CueMax - CueMinS);
        ResetLeash();  // TradeDrill.Leash.cs: he holds his spot from here to the cue
        ResumeCue(now);  // TradeDrill.Afk.cs: back from a pause, the cue ResumeS after his input
    }

    /// <summary>Wait, each tick of the wait: his first input, then ReadyS, then the rep's clock.</summary>
    void WaitInput(float now)
    {
        Leash(now);  // TradeDrill.Leash.cs: from the rep's clock on, he holds his spot
        HoldForGun(now);  // TradeDrill.Gun.cs: no cue before his gun can fire
        if (!_waiting) return;
        if (_inputAt == null && Input(now)) _inputAt = now;
        if (_inputAt is not { } t || now - t < ReadyS) return;
        (_waiting, _playing) = (false, true);
        _readyS = Math.Round(now - _spawnAt, 2);
        _d.Trace($"first rep: his input {t - _spawnAt:0.00}s after the spawn, the clock starts");
        ResetKnife();  // the wait is no part of the rep
        ResetStop();
        Clock(now);
    }

    /// <summary>A key held (not the scoreboard) or his view turned; the self-test's bot: forward TestInputS in.</summary>
    bool Input(float now)
    {
        if (_d.Test) return now - _spawnAt >= TestInputS;
        if (_d.Me()?.PlayerPawn.Value is not { } pawn) return false;
        var keys = pawn.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] : 0;
        var (p, y) = (pawn.EyeAngles.X, pawn.EyeAngles.Y);
        var turned = MathF.Abs(p - _pitch) > TurnDeg || MathF.Abs(y - _yaw) > TurnDeg;
        (_pitch, _yaw) = (p, y);
        return (keys & ~PlayerButtons.Scoreboard) != 0 || (turned && now - _spawnAt >= SettleS);
    }
}
