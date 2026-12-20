// One big sentence at a time (kuhy, review 1797711430, the trade drill: "the text is barely visible, he wants one
// sentence at a time and a bigger font"; the HUD budget in CLAUDE.md). A drill that sets OneSentence (and BigHud)
// shows on the HUD only the first line of every flash, and the drill's own text only while no flash is up, so the
// screen never holds more than one sentence. What would have been the rest (the lap, band, time left, "in a row",
// the second and third flash lines) goes to his console (PrintToConsole, `~` in game) and the server log.
// The trade drill is the first to set it; the other drills are ported one by one (BigHud, then OneSentence).
using System.Text.RegularExpressions;

namespace DrillCore;

/// <summary>A flash split into its one sentence for the screen and the rest for the console.</summary>
public static class Sentence
{
    static readonly Regex Spaces = new(@"\s{2,}", RegexOptions.Compiled);

    /// <summary>The non-blank lines of `text`, each trimmed and its runs of spaces made one.</summary>
    public static string[] Lines(string text) =>
        text.Split('\n').Select(l => Spaces.Replace(l.Trim(), " ")).Where(l => l != "").ToArray();

    /// <summary>The first line: the one sentence ("" for no text).</summary>
    public static string First(string text) => Lines(text).FirstOrDefault() ?? "";

    /// <summary>The lines after the first, for the console.</summary>
    public static string[] Rest(string text) => Lines(text).Skip(1).ToArray();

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

    /// <summary>Flash's text under OneSentence: its first line is the sentence, the others go to the console.</summary>
    string Said(string text)
    {
        foreach (var l in Sentence.Rest(text)) Console(l);
        return Sentence.First(text);
    }

    void Shown(string body) => ShownLines = Math.Max(ShownLines, Sentence.Count(body));
}
