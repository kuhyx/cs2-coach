// What he reads on screen: big text under the crosshair (DrillCore.ScreenText; kuhy, 2026-12-18:
// "make the font size AT LEAST 2 as big and the text inside AT LEAST 2 shorter"), within the
// CLAUDE.md HUD budget. Two lines, "5/8 CT flash from Long A" / "BLIND 2 s · 44:45"; a rep's start
// flash says what is new ("FIRST THROW COUNTS", "REPEAT: blue ring, blue dot, same jump": Repeat.cs), a throw's result flash is one word and one
// number, "USEFUL 2.4 s", a wasted one with why ("MOVING 143 u/s", "340 u short-left", Show.cs).
// The try, lap, streak, match numbers and session totals are in the rows, not on the screen.
using DrillCore;

namespace UtilityDrill;

public sealed partial class UtilityDrill
{
    /// <summary>The rep's start flash: what is new at this throw.</summary>
    string Cue(Tally t) => (_react && t.Try == 0 ? "BOTS REACT · " : "")
        + (_repeat is { } b ? b.Cue : t.Counts ? "FIRST THROW COUNTS" : t.Try > 0 ? "AGAIN: green = your match"
           : t.Again ? "ONCE MORE: behind your match" : $"LAP {t.Lap}");

    string HudBody()
    {
        if (_tally == null || Current is not { } s) return "UtilityDrill: no utility spots on this map yet";
        if (_phase == Phase.Done) return $"DONE · {_tally.Score}";
        var task = _phase switch
        {
            Phase.Flying => "in the air...",
            Phase.Counting => s.Fire ? $"burning {_fx.Hit:0} HP" : "...",
            _ => _shown ? "PRACTICE: does not count" : s.Goal,
        };
        return _tally.Line(s) + "\n" + task + " · " + DrillKit.Clock(_d.SecondsLeft());
    }
}
