// The mastered spot's tighter window in the game (Model.Master.cs has the rule and why). A kill past it flashes
// "Slow 2.6" in place of "TRADED 2.7"; his window goes to the console, with ", again" when the spot comes again. No window
// on a P250 rep (Scaffold.cs). Each rep row logs "window_s" (null: none), "slow" and "streak" (the spot's full-speed
// trades in a row this lap, after the rep); coach.trademaster replays the rules on them.
// Self-test: the window comes after TestMasterTrades full-speed trade and only from lap TestMasterLap, so the staged
// reps of laps 1 and 2 stay as they are. There both bots are held until TestSlowS past the window, so the kill is slow;
// the session ends once the spot's repeat was played (Test.cs TestCovered).
using System.Globalization;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const int TestMasterLap = 3, TestMasterTrades = 1;
    const float TestSlowS = 0.2f;

    float? _masterS;  // the rep's tighter window
    bool _slow;       // the rep ended past it
    bool _owed, _testRepeated;  // self-test: the last counted rep owes a slow kill's repeat; one was played

    /// <summary>The current spot's tighter window, null if it has none.</summary>
    float? MasterWindow() => _scaffold || _progress is not { } p ? null
        : !_d.Test ? p.MasterS() : p.Lap >= TestMasterLap ? p.MasterS(TestMasterTrades) : null;

    /// <summary>How long the killer holds after mutual sight; in the self-test, past the window until a kill was slow.</summary>
    float HoldS()
    {
        var react = _progress!.ReactS(Current!.ReactS);
        return _d.Test && !_owed && !_testRepeated && MasterWindow() is { } w
            ? MathF.Max(react, w + TestSlowS - SinceCue()) : react;
    }

    /// <summary>A rep's end: a counted one goes to the spot's progress, judged on its window.</summary>
    void Judge(string result)
    {
        (_masterS, _slow) = (null, false);
        if (!Counts(result)) return;
        _masterS = MasterWindow();
        _testRepeated |= _owed && _progress!.Run > 1;
        _progress!.Record(result == "traded", result, _sawS, _cueOff, SinceCue(), _masterS);
        _progress.NoteSight(_sawYaw);  // Model.Aim.cs
        _slow = _progress.Slow;
        _owed = _slow && _progress.Again;
        if (_slow) _d.Trace($"slow kill: {SinceCue()} s, window {_masterS} s");
    }

    /// <summary>A trade's flash: the HUD shows its first line, the console the rest.</summary>
    string TradedText() => !_slow ? Word("TRADED", SinceCue()) : string.Create(CultureInfo.InvariantCulture,
        $"Slow {SinceCue():0.0}\nyour window here: {_masterS:0.0#} s{(_progress!.Again ? ", again" : "")}");

    /// <summary>The row's window fields and the spot's run in the lap.</summary>
    Dictionary<string, object?> MasterRow() => new()
    { ["window_s"] = _masterS, ["slow"] = _slow, ["streak"] = _progress!.Streak[_progress.Current] };
}
