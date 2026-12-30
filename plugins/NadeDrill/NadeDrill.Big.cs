// NadeDrill: one big sentence on the HUD (kuhy, 2026-12-20: "there should be at most one sentence at all times in
// ALL DRILLS EVERYWHERE, and the font size should be MUCH BIGGER, see how trade your mate managed that"; reviews
// 1797862708 and 1797863474: about 7 lines of text at 11 s, 4 at 33.8 s, and a bias line about another lineup, the
// Ramp flash, under the Closet Molotov). DrillCore's Drill runs OneSentence + BigHud here, as in the trade drill
// (Sentence.cs): the HUD holds one sentence, a flash replaces the drill's text and shows its first line alone.
// Before a throw: the short call and its one action, "CT Spawn: left click", "Waterfall: LEFT+RIGHT click", "A Short:
// JUMPTHROW", a call only the call, "Flash: Retake from Jungle" (review 1798458821: "T A Short Smoke From Drum (stand
// still, left click): left click" said the click twice, at the very end; he threw the waterfall with the wrong click 3
// times in a row and twice forgot A Short's jump). The try right after a throw with the wrong click or no jump says only
// the action, "LEFT+RIGHT click" (Told). The whole label is on his console (SpotLine). The row's "throw_line" is this
// sentence (with marks on screen his landmark stands for the call: Landmark.cs); a weak lap's hint, a nudge or a refind shows in its place (HudBody), and so does the start flash's first
// line for 2 s ("This one counts", "Again: MARKS").
// A result: one word and one number, "LANDED 3", "EDGE 158", "MISSED 292" ("SELF-FLASHED 4.8 s" in its place), and
// after FirstS its fix in its place ("aim 2° HIGHER, 1° more LEFT", "aim was right, STOOD 20 u AHEAD of the spot
// ring"), never under it; a throw-type miss leads with its "STAND-STILL lineup: you jumped (up 139 u/s)" (TechSwitch.cs),
// the word after it. PAUSED, the picture and the wait for a retest are one sentence each.
// The set's call, the place in the lap, the view, the score and clock, the suspect, bias and technique lines, a
// result's other lines and what comes next go to his console (`~`, Drill.Console) at each throw's start and end.
// Each throw row says "hud_lines" (the most lines the HUD showed since the row before: 1) and "technique".
using System.Text.RegularExpressions;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Modules.Timers;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    const float FirstS = 1.2f;   // a result's first sentence this long, then its second in its place

    /// <summary>The HUD's one sentence while no flash is up.</summary>
    string HudBody()
    {
        if (_tally == null || Current is not { } s) return "NadeDrill: no lineups on this map yet";
        if (_phase == Phase.Done) return DoneHud();   // Rush.cs
        if (_camFrom != null || TurnHud()) return "";   // the smoke camera, a turn away (Turn.cs): nothing in its way
        if ((PictureHud() ?? WaitHud()) is { } pic) return pic;   // Picture.cs, Wait.cs
        if (_awayFrom != null) return AwayHud(Server.CurrentTime);   // Idle.cs
        return _phase == Phase.Flying ? "In the air" : RefindHud() ?? NudgeHud() ?? MixWord(s) ?? WeakHint() ?? ThrowLine(s);   // Refind.cs, CallNudge.cs, WrongAim.cs, Weak.cs
    }

    string _line = "";                  // this throw's ThrowLine, for its row
    (string Label, string Act)? _lapse;  // the last throw's lineup and action, when he got its click or its jump wrong

    /// <summary>Before a throw: the call alone; after a slip on this lineup its action alone; else both.</summary>
    string ThrowLine(Spot s) => Sentence.First(_view == "call" ? s.Callout ?? s.Label
        : _lapse is { } f && f.Label == s.Label ? f.Act : $"{Named(s)}: {Action(s)}");   // Landmark.cs

    /// <summary>The row's "throw_line"; whether this throw had the wrong click or no jump. Another lineup's throw
    /// (`_wrong`) is no slip of the hand: the next try needs the call.</summary>
    void Told(Dictionary<string, object?> row, Spot s)
    {
        row["throw_line"] = _line;
        MarkRow(row, s);   // Landmark.cs
        var click = _clickName != null && s.Click != null && _clickName != s.Click;
        _lapse = _wrong == null && (click || s.Jumps && _tech != null) ? (s.Label, Action(s, click)) : null;   // TechSwitch.cs
    }

    static readonly Regex CallRx = new(@"^[^:(]+: |, \d+ of \d+ ways$|\s*\(.*"),   // "Smoke: Window, 1 of 6 ways": Window
        FromRest = new(@"\s+from\s.*", RegexOptions.IgnoreCase),
        NadeRx = new(@"\b(smoke|flash|molotov|he|grenade)\b(\W?\d\b|-\w\b)?", RegexOptions.IgnoreCase);

    /// <summary>Where it goes, short: the callout when the label says it too ("CT Spawn"), else the label's own place:
    /// the book calls 14 Dust2 smokes "T B2 Mid", his "Mid Doors From Suicide" and "Xbox to mid door waterfall smoke" too.</summary>
    public static string ShortCall(Spot s)
    {
        static IEnumerable<string> Words(string t) => Regex.Matches(t.ToLowerInvariant(), "[a-z0-9]+").Select(m => m.Value);
        var name = BiasStale.Short(s.Label);   // no side, no brackets
        var call = CallRx.Replace(s.Callout ?? "", "");
        if (call == "" || Words(call).Except(Words(s.Label.Split('(')[0])).Any())
            call = name.Contains("waterfall", StringComparison.OrdinalIgnoreCase) ? "Waterfall"
                : string.Join(' ', NadeRx.Replace(FromRest.Replace(name, ""), " ").Split(new[] { ' ', '-', '_' }, StringSplitOptions.RemoveEmptyEntries));
        return Regex.Replace(call == "" ? name : call, @"\bCt\b", "CT");
    }

    /// <summary>The throw in a few words: "left click", "crouch, RIGHT click", "JUMPTHROW" (its usual left click goes
    /// unsaid), what is not a plain left click in capitals. `click`: he used another button, so his is named, in capitals.</summary>
    public static string Action(Spot s, bool click = false)
    {
        var parts = new List<string>();
        if (s.Move switch
            {
                "standing" or "" => (string?)null, "crouching" => "crouch", "W" => "hold W",
                var m => m.Replace("running", "run").Replace("walking", "walk").Replace('_', ' '),   // "run one step", "walk two steps", "run left"
            } is { } move) parts.Add(move);
        if (s.Jumps) parts.Add("JUMPTHROW");
        if (Release.Name(s.Click) is { } c && (click || !s.Jumps || s.Click != "left"))
            parts.Add(click || s.Click != "left" ? c[..^6].ToUpper() + c[^6..] : c);   // "LEFT+RIGHT click"
        return parts.Count == 0 ? "throw" : string.Join(", ", parts);
    }

    /// <summary>A throw's start: the start flash (its first line on the HUD), the rest of the old HUD on his console.</summary>
    void StartFlash(Spot s)
    {
        SayMastered();   // Focus.cs
        if (_tally!.Throws == 0) _lapse = null;   // a new session's first throw
        _markSpot = s;
        _line = ThrowLine(s);
        if (_d.Test) TestMark(s);   // Landmark.cs
        _d.Flash(StartWord(s) + (SetCall(s) is { Length: > 0 } c ? "\n" + c : ""), 2f);   // Retest.cs, Sets.cs
        var lines = (_view == "call" ? "" : SpotLine(s)) + "\n" + HintOf(s) + " · " + _tally!.Footer(_d.SecondsLeft()) + s.Suspect + LastLine(s);
        foreach (var l in Sentence.Lines(lines)) _d.Console(l);   // Recall.cs, Retest.cs, Release.cs, Bias.cs, Technique.cs
    }

    /// <summary>A throw's result: its first sentence for FirstS, then its second in its place; all of it,
    /// what comes next (`help`) and the score on his console.</summary>
    void BigResult(string text, string help, float s)
    {
        foreach (var l in Sentence.Lines(text + BadNext(help))) _d.Console(l);
        if (_tally != null) _d.Console(_tally.Footer(_d.SecondsLeft()));
        var said = BadSaid(Sentence.Lines(text.Replace(" (shown)", "")));   // BadLineup.cs
        if (said.Length == 0) return;
        _d.Flash(said[0], said.Length > 1 ? FirstS : s);
        if (said.Length < 2) return;
        var rep = _rep;
        AddTimer(FirstS, () => { if (rep == _rep && _phase is Phase.Pause or Phase.Done) _d.Flash(said[1], s - FirstS); },
                 TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>The row's "hud_lines": the most lines the HUD showed since the row before; counted again from here.</summary>
    int HudLines()
    {
        var n = _d.ShownLines;
        _d.ResetShown();
        return n;
    }
}
