// StrafeFlow: one big sentence on the HUD (kuhy, 2026-12-20: "there should be at most one sentence at all times
// in ALL DRILLS EVERYWHERE, and the font size should be MUCH BIGGER, see how trade your mate managed that";
// review 1797861550: self pace showed the big streak and a center-text result line under it, the intro was three
// sentences, the end screen several lines). DrillCore's BigHud + OneSentence (idea 1797711430-3), as the trade and
// strafe drills: the screen holds one sentence in big text under the crosshair, made in Line() alone and drawn
// each tick in its color:
//   - cue pace: the cue ("D  >>>", "<<<  A" green, STOP red), between cues the last result ("CLEAN 85 ms") in
//     the old sign's color (green clean, yellow up to LetGoMs, red past it), "Keep your crosshair still" while off;
//   - self pace: the last result, "STREAK 3" after a clean stop, "LATE 62 ✓79", "SLOW 210 ✗79", "LET GO 240",
//     in its gap's color (Gap.cs); the key prompt (Prompt.cs, orange) in its place while prompted, "NOW D"
//     after a skipped same-side run (Turn.cs);
//   - "Press, then lift." before the first stop (the lead's "LEFT RUNS ONLY: stop with D"), "Clean 12" at the end.
// A level up is a 3 s line in its place. The rest (the intro's detail, counts, clock, trends) goes to his
// console (Drill.Console) at each stop and at the end. Each stop row says "hud_lines" (the most lines the HUD
// showed since the last stop: 1) and "hud_color" (its result's color); coach/strafeflowbig.py checks them,
// and in the self-test "hud_lead", how far ahead the text stood on the fastest tick (ScreenText's lead).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;
using Color = System.Drawing.Color;

namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    const string PressLift = "Press, then lift.";
    const string CueIntro = "On STOP, tap the other key.";

    string _said = "", _told = "", _drawn = "";  // the timed line; the result Told colored; the text on screen
    float _saidUntil;
    Color _toldColor = Color.White;

    /// <summary>The one sentence on his screen now, and its color.</summary>
    (string Text, Color Color) Line()
    {
        if (_d.Session is not { } s || _phase == Phase.Idle) return ("", Color.White);
        if (_phase == Phase.Done) return ($"Clean {_n.Clean}", Color.White);
        var self = Self(s);
        if (!self && _phase == Phase.Move) return (_dir > 0 ? "D  >>>" : "<<<  A", Color.Lime);
        if (!self && _phase == Phase.Stop) return ("STOP", Color.Red);
        if (self && Now(s) is { } n) return (n, Color.White);
        if (self && Prompted() is { } p) return (p, Color.Orange);
        if (Server.CurrentTime < _saidUntil) return (_said, Color.White);
        if (!self && _away) return ("Keep your crosshair still", Color.White);
        if (_last == "") return (Lead(s) ? LeadText(s) : self ? PressLift : CueIntro, Color.White);
        return (_last, _last == _told ? _toldColor : Color.White);
    }

    string HudBody() => Line().Text;  // DrillCore's redraw shows the same sentence

    /// <summary>Each tick: the sentence when it changed, its color always.</summary>
    void Draw(CCSPlayerController me)
    {
        var (text, c) = Line();
        if (text != _drawn) ScreenText.Show(me, _drawn = text);
        if (ScreenText.Entity is not { } t || t.Color.ToArgb() == c.ToArgb()) return;
        t.Color = c;
        Utilities.SetStateChanged(t, "CPointWorldText", "m_Color");
    }

    /// <summary>A line for `s` seconds: its first line on the HUD, the rest on his console.</summary>
    void Say(string text, float s, float now)
    {
        (_said, _saidUntil) = (Sentence.First(text), now + s);
        foreach (var l in Sentence.Rest(text)) _d.Console(l);
    }

    /// <summary>A judged stop: its result's color, and what the HUD left out on his console.</summary>
    void Told(Session s, bool self, string result, int? ms)
    {
        (_told, _saidUntil) = (_last, 0);
        _toldColor = self ? _gapColor : Shade(result, result == "let_go" ? null : _decelMs ?? ms);
        _d.Console($"stop {_n.Stops}: {_last} · {Counts(s)}");
    }

    string Counts(Session s)
    {
        var pct = _n.Stops > 0 ? $" ({100 * _n.Clean / _n.Stops} %)" : "";
        var missed = (_n.Missed > 0 ? $" · cue missed {_n.Missed}" : "") + (_n.Off > 0 ? $" · off the gun {_n.Off}" : "");
        var left = s.Stops > 0 ? $"{Math.Max(0, s.Stops - _n.Synced)} stops · " : "";
        return $"flow {_n.Streak} · {L.Title} best {_n.Bests[_n.Level]} · clean {_n.Clean}/{_n.Stops}{pct}{missed} · {left}{DrillKit.Clock(_d.SecondsLeft())} left";
    }

    /// <summary>A stop row's HUD: the most lines shown since the last stop, the result's color.</summary>
    void BigRow(Dictionary<string, object?> row)
    {
        row["hud_lines"] = _d.ShownLines;
        _d.ResetShown();
        if (ScreenText.TakeLed() is { } led && _d.Test) row["hud_lead"] = led;
        row["hud_color"] = $"#{_toldColor.ToArgb() & 0xFFFFFF:x6}";
    }

    /// <summary>The end: "Clean N" on the HUD, the end screen's lines on his console.</summary>
    Dictionary<string, object?> Ended(Dictionary<string, object?> row)
    {
        var text = $"Session over{NextSaid()} · {(_d.Session is { } s ? Counts(s) : "")}{TrendLine()}";
        foreach (var l in Sentence.Lines(text)) _d.Console(l);
        row["hud"] = Line().Text;
        if (_d.Me() is { } me) Draw(me);
        return row;
    }
}
