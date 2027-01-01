// The win on the screen (Model.Won.cs has the rule): "WON 85" (his full-speed trade %) for 4 s in place of the next
// sentence, a row {"event": "won", "lap", "pct", "active_min"} from which the coach counts the block as done
// (coach.tradewon), "LAP WON 4" for each lap he clears after it, and "WON 85" again when the session is over or the
// coach closes it (DrillCore Drill.Closing).
namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float WonS = 4f;

    string WonText => _progress is { Won: true } p ? $"WON {p.Pct}" : "";

    /// <summary>A rep's end, after its flashes: the win, if this rep made it. Returns the pause to the next rep.</summary>
    float WonStep()
    {
        if (_progress is not { } p) return PauseS;
        p.AnyLap = _d.Test;
        if (!p.CheckWon()) return PauseS;
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "won", ["lap"] = p.WonLap, ["pct"] = p.Pct,
            ["active_min"] = Math.Round(_d.Session!.Minutes - _d.SecondsLeft() / 60, 1),
        });
        _d.Flash(WonText, WonS);
        return WonS;
    }

    /// <summary>NewLap()'s flash: once won, a lap he cleared is "LAP WON n" (the rest to his console).</summary>
    string LapText(string next) => _progress is { Won: true, LapWasCleared: true } p ? $"LAP WON {p.Lap - 1}\n{next}" : next;
}
