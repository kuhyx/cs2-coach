// One big sentence on screen, as in the trade drill (idea 1797867216-2; review 1797867216: three small lines at once,
// the spot with its last 3, the rules with the clock, the idle shots, barely readable at 46.62 s). The Drill runs
// BigHud + OneSentence (DrillCore Sentence.cs, ScreenText.cs): one short sentence in big text under the crosshair.
// Before the duel "Stop, head: 1/2" (the spot's counted wins of the ones it needs; a stop-check or swing rep: its
// instruction; a spot with a height miss: PeekReplay.Aim.cs's correction; else a two-enemy spot, a swing one too:
// the killer's side, "Killer LEFT: 0/2", PeekReplay.Side.cs), nothing in the fight itself, then the result as one word and one number in its place: "HEAD 2/2",
// "SLOW 0.51", "SLID 154", "HIGH 5.0°" (the headline's number, else the spot's count). The headline and the
// result's other lines, the spot line, the rules with the clock, the idle shots and "Spot cleared" go to his console
// at the rep's end (Drill.Console); the Done screen's crosshair lines at the end. The rep row logs "hud_result" (the
// sentence the result put on the HUD) and "hud_lines" (the most lines the HUD showed since the last rep: 1).
using System.Text.RegularExpressions;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    static readonly Regex Number = new(@"(\d+(?:\.\d+)?)( ?°)?", RegexOptions.Compiled);

    /// <summary>The HUD's sentence while no flash is up and the session runs.</summary>
    string BigLine() => _phase == Phase.Wait ? AwayHud() : _phase == Phase.Fight ? ""
        : CheckHud() ?? (SwingRep ? FirstHud() : null) ?? SwingHud() ?? AimHud() ?? FirstHud() ?? $"Stop, head: {_progress!.Heads}";  // StopCheck.cs, Swing.cs, Aim.cs, Side.cs

    /// <summary>A rep's end: the result's one word and number on the HUD, its lines and the spot's on his console,
    /// then the row with what the HUD showed.</summary>
    void BigEnd(Dictionary<string, object?> row, string result, bool afk, Spot s)
    {
        var told = Told(result, _firstHead, _oneShot);  // first: NearTold decides StopText's line
        var rest = EndText(result) + DuelText(result) + StopText() + (afk ? "" : HintText());
        row["hud_result"] = _d.Flash(BigWord(result, told, rest, row["counted"] is true) + "\n" + told + rest, 2.5f);
        _d.Console($"{_progress!.Line(s.Label)} | {_progress.Footer(_d.SecondsLeft())}"
            + (_safety.Total > 0 ? $" | idle {_safety.Total}: no shooting between reps" : ""));
        row["hud_lines"] = _d.ShownLines;
        if (_hintSaid != null) row["hint_said"] = _hintSaid;  // PeekReplay.Hint.cs
        _d.ResetShown();
        ChatEnded(row);  // PeekReplay.Chat.cs
        _d.Row(row);
    }

    /// <summary>The result's one word and one number: the headline's number (a pistol spam: its taps' ms), else the
    /// spot's count.</summary>
    string BigWord(string result, string told, string rest, bool counted)
    {
        if (!counted && AtOther(result)) return AtOtherWord();  // PeekReplay.AtOther.cs
        if (!counted && FirstOffWord(told) is { } miss) return miss;  // FirstOff.cs: the bigger of its two errors
        var word = counted ? (_firstHead == true ? "HEAD" : "KILL") : BigWord(result, told);
        var m = Number.Match(result == PistolSpam ? rest : told);
        var num = counted || result == SprayMiss || told.Contains("first bullet") || !m.Success ? _progress!.Heads : m.Groups[1].Value + (m.Groups[2].Success ? "°" : "");
        return $"{word} {num}";
    }

    string BigWord(string result, string told) => told switch
    {
        _ when told.Contains("HIGH here") => "HIGH",  // Bias.cs
        _ when told.Contains("LOW here") => "LOW",
        _ when told.Contains("BEFORE HE SHOWED") => "EARLY",  // Early.cs
        _ when told.Contains("letting go") || told.Contains("let go") => "SLID",  // Near.cs, a release (Stop.cs)
        _ when told.Contains("of your crosshair") => told.Contains("LEFT") ? "LEFT" : "RIGHT",  // Offset.cs, a slow win's pre-aim miss (Trigger.cs)
        _ => result switch
        {
            WonMoving or MovingAgain => "MOVING",
            WonNoCounter => "SWING",
            WonExposed => "SCOPED",
            WonTrig => "LATE",  // Trigger.cs
            WonSlow => "SLOW",
            WonFollowup or MovedBurst => "MOVED",
            SprayMiss => "BURST",
            PistolSpam => "SPAM",
            NoFollowup => "ALIVE",
            HeldLoss => "HELD",
            StayedAfterMiss => "STAYED",
            WrongTarget => "WRONG",
            Afk => "AWAY",
            BotStuck => "STUCK",
            OffScript => "OFF",
            "lost" => "LOST",
            "won" => told.Contains("off the gun") ? "SWAP" : told.Contains("other one") ? "OTHER" : told.Contains("CZ") ? "HELD"
                : told.Contains("body first") ? "BODY" : _hint ? "HINT" : "STAGE",
            _ => "TIME",
        },
    };

    /// <summary>The session's end: the Done screen's crosshair lines on his console.</summary>
    void DoneConsole()
    {
        foreach (var l in Sentence.Lines(OffsetHud())) _d.Console(l);  // PeekReplay.Offset.cs
    }
}

public sealed partial class Progress
{
    /// <summary>The current spot's counted wins of the ones it needs: lap 1 in its last Window reps, later laps in a
    /// row; below Top the stage's wins of the RaiseWins that take it up (Stage.cs).</summary>
    public string Heads => Low ? $"{Math.Min(RaiseWins, _steps[Current][Math.Max(0, _steps[Current].Length - RaiseReps)..].Count(c => c == 'W'))}/{RaiseWins}"
        : $"{Math.Min(Need, Lap == 1 ? Last[Current].Count(c => c == 'W') : Streak[Current])}/{Need}";
}
