// One big sentence at a time (kuhy, review 1797711430, the trade drill: "the text is barely visible, he wants one
// sentence at a time and a bigger font"; the HUD budget in CLAUDE.md). A drill that sets OneSentence (and BigHud)
// shows on the HUD only the first line of every flash, and the drill's own text only while no flash is up, so the
// screen never holds more than one sentence. What would have been the rest (the lap, band, time left, "in a row",
// the second and third flash lines) goes to his console (PrintToConsole, `~` in game) and the server log.
// Every drill sets both (tools/onesentence.py fails a commit and CI without them). A line holding two sentences
// (interpolated text the check can't read) is cut at its first sentence end here, the rest to the console too.
using System.Text.RegularExpressions;

namespace DrillCore;

/// <summary>A flash split into its one sentence for the screen and the rest for the console.</summary>
public static class Sentence
{
    static readonly Regex Spaces = new(@"\s{2,}", RegexOptions.Compiled);

    /// <summary>The non-blank lines of `text`, each trimmed and its runs of spaces made one.</summary>
    public static string[] Lines(string text) =>
        text.Split('\n').Select(l => Spaces.Replace(l.Trim(), " ")).Where(l => l != "").ToArray();

    // A sentence end: . ! or ? (a closing quote or bracket may follow) before a space and more text. A decimal
    // ("0.4 s") has no space after its dot. tools/onesentence.py uses the same rule.
    static readonly Regex End = new(@"(?<=\S[.!?][""')\]]?)(?<!\b(?:vs|e\.g|i\.e|approx)\.)\s+(?=\S)", RegexOptions.Compiled);

    /// <summary>The sentences of `text`: its lines, each cut at its sentence ends.</summary>
    public static string[] Parts(string text) => Lines(text).SelectMany(l => End.Split(l)).ToArray();

    /// <summary>The first sentence: the one on the HUD ("" for no text).</summary>
    public static string First(string text) => Parts(text).FirstOrDefault() ?? "";

    /// <summary>The sentences after the first, for the console.</summary>
    public static string[] Rest(string text) => Parts(text).Skip(1).ToArray();

    /// <summary>How many lines a HUD text shows.</summary>
    public static int Count(string text) => text == "" ? 0 : text.Split('\n').Length;
}

public sealed partial class Drill<TSession>
{
    /// <summary>The HUD holds one sentence at a time (needs BigHud): a flash shows its first line alone and
    /// replaces the drill's text; the rest of it goes to his console.</summary>
    public bool OneSentence { get; init; }

    /// <summary>The most lines the HUD showed since ResetShown (the rep rows log it: always 1 for OneSentence).</summary>
    public int ShownLines { get; private set; }

    public void ResetShown() => ShownLines = 0;

    /// <summary>A line in his console (and the server log): what the HUD no longer has room for.</summary>
    public void Console(string line)
    {
        Trace("console: " + line);
        if (Me() is { IsBot: false } me) me.PrintToConsole(line);  // the self-test's "him" is a bot: printing to one crashed the test server
    }

    string _cutFor = "";  // the HudBody sentence whose rest the console already has (Hud runs twice a second)

    /// <summary>The drill's own HUD text, cut to one sentence under OneSentence; the rest to the console once.</summary>
    string Own(string body)
    {
        if (!OneSentence) return body;
        var first = Sentence.First(body);
        var rest = Sentence.Rest(body);
        if (rest.Length > 0 && first != _cutFor)
        {
            _cutFor = first;
            foreach (var l in rest) Console(l);
        }
        return first;
    }

    /// <summary>Flash's text under OneSentence: its first sentence is shown, the others go to the console.</summary>
    string Said(string text)
    {
        foreach (var l in Sentence.Rest(text)) Console(l);
        return Sentence.First(text);
    }

    void Shown(string body) => ShownLines = Math.Max(ShownLines, Sentence.Count(body));
}
