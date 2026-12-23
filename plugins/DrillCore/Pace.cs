// The self-test's game speed follows what the PC can run (kuhy, 2026-12-22: "make it faster without weakening
// verification"). A session's Timescale is the top speed: 8 for peeks. On a loaded PC a frame takes longer than the
// 0.1 s of real time the engine plays in one, so at 8 each frame is 51 ticks: 0.8 s of game time in which no command of
// a plugin (bot_stop) takes effect. The bots stood in front of each other without a shot, and the e2e of unchanged code
// failed (2026-12-23, load 45-55: 9 checks). Such a server is behind by the same share at any speed, so it goes down to
// Low, where a frame is 26 ticks at most and every other drill's e2e passes under that load, and no lower: that only
// takes longer. An idle PC stays at the top speed; no check changes; his own sessions never get here.
using System.Diagnostics;
using System.Globalization;
using CounterStrikeSharp.API;

namespace DrillCore;

/// <summary>The speed: each window's ticks a real second against the ones the speed asks for.</summary>
public sealed class Pace(float top)
{
    readonly float _top = top;

    public const float TickRate = 64, WindowS = 0.5f;  // a window: real seconds
    const float Behind = 0.9f;   // under this share of the asked ticks: the server falls behind
    const int BadWindows = 2;    // this many in a row: down to Low (one is a hitch: the hot reload, a map's load)
    const float Low = 4;
    const float Up = 1.08f;      // a step back up
    const int GoodWindows = 4;   // after this many windows in a row that kept up

    int _bad, _good;

    public float Speed { get; private set; } = top;

    /// <summary>A window's ticks a real second: true if the speed changed.</summary>
    public bool Next(float ticksPerS)
    {
        var was = Speed;
        if (ticksPerS < Behind * TickRate * Speed)
        {
            _good = 0;
            if (++_bad >= BadWindows) Speed = Math.Min(Low, _top);
        }
        else
        {
            _bad = 0;
            if (++_good < GoodWindows) return false;
            _good = 0;
            Speed = Math.Min(_top, Speed * Up);
        }
        return Speed != was;
    }
}

public sealed partial class Drill<TSession>
{
    Pace? _pace;  // self-test at more than 1 times the speed only
    readonly Stopwatch _paceAt = new();
    int _paceTick;

    /// <summary>The session's top speed, at its start and after a hot reload.</summary>
    void StartPace(float top)
    {
        _pace = new Pace(top);
        Server.ExecuteCommand("sv_cheats 1");
        SetSpeed(top);
    }

    void SetSpeed(float speed)
    {
        Server.ExecuteCommand($"host_timescale {speed.ToString("0.##", CultureInfo.InvariantCulture)}");
        _paceTick = Server.TickCount;
        _paceAt.Restart();
    }

    /// <summary>Every 0.1 s of game time: a window is over, its ticks counted.</summary>
    void PollPace()
    {
        var s = _paceAt.Elapsed.TotalSeconds;
        if (_pace == null || s < Pace.WindowS) return;
        var rate = (float)((Server.TickCount - _paceTick) / s);
        if (_pace.Next(rate))
        {
            Trace($"self-test speed {_pace.Speed:0.##}: the server ran {rate:0} ticks a second");
            SetSpeed(_pace.Speed);
            return;
        }
        _paceTick = Server.TickCount;
        _paceAt.Restart();
    }
}
