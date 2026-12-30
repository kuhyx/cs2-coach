// NadeDrill: his own landmark for a lineup (review 1798454969: blind first throws 0 of 5 while later blind throws on
// the same lineups were 13 of 14, so the picture is lost between days, and cs2util's "instruction" is empty for 5 of
// those 6 lineups). "!mark tip of the antenna" in chat saves his words for the lineup
// of this throw in marks.json beside results.jsonl, across sessions. On a throw with marks on screen (learn, hints,
// fade, nudge) the big sentence is then "Tip of the antenna: JUMPTHROW" in place of the call, and the picture after a
// counted miss says it too. Never on a blind throw or a call. No words of his: the book's "aim at ..." sentence when
// it names something short, else the sentence as before. The row's "mark" / "mark_pictured": the landmark in this
// throw's sentence / on the picture before it (null: none).
using System.Text.Json;
using System.Text.RegularExpressions;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Commands;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    const int MarkChars = 40;   // one short sentence in the big font
    const string TestMarkWords = "e2e antenna tip";   // coach/nadelandmark.py
    Dictionary<string, string>? _marks;
    Spot? _markSpot;            // this throw's lineup: the one "!mark" names, in the pause after it too
    string? _markPictured;      // the landmark the last picture showed
    readonly HashSet<string> _testMarked = new();

    string MarksFile => Path.Combine(_d.Dir, "marks.json");

    static string MarkKey(string map, Spot s) => $"{map}|{s.Label}";

    Dictionary<string, string> MarkStore()
    {
        if (_marks != null) return _marks;
        try { _marks = File.Exists(MarksFile) ? JsonSerializer.Deserialize<Dictionary<string, string>>(File.ReadAllText(MarksFile)) : null; }
        catch (Exception ex) when (ex is IOException or JsonException) { _d.Trace($"marks not read: {ex.Message}"); }
        return _marks ??= new();
    }

    /// <summary>His words as one short sentence's start: no brackets or sentence ends, cut at a word.</summary>
    public static string MarkWords(string raw)
    {
        var t = Regex.Replace(raw, @"\([^)]*\)?|[()""]|[.!?]+(?=\s|$)", " ");
        t = Regex.Replace(t, @"\s+", " ").Trim(' ', ',', ':', ';', '-');
        if (t.Length > MarkChars) t = t[..(t.LastIndexOf(' ', MarkChars) is > 0 and var i ? i : MarkChars)].TrimEnd(' ', ',', ':', ';', '-');
        return t == "" ? "" : char.ToUpper(t[0]) + t[1..];
    }

    /// <summary>The book's "Aim at the top of the metal pole." as "Top of the metal pole"; null when it names nothing
    /// (a pointer at its own pictures) or is too long.</summary>
    public static string? BookMark(string? instruction)
    {
        foreach (var line in (instruction ?? "").Split(new[] { '\n', '.', ';' }, StringSplitOptions.RemoveEmptyEntries))
        {
            var m = Regex.Match(line.Trim(), @"^aim(?:ing)?\s+(?:at\s+)?(?:the\s+)?([^,]+)", RegexOptions.IgnoreCase);
            var words = m.Groups[1].Value.Trim();
            if (m.Success && words.Length <= MarkChars && !Regex.IsMatch(words, "preview|reference|preset|marker|tutorial|video|crosshair", RegexOptions.IgnoreCase))
                return MarkWords(words);
        }
        return null;
    }

    string? Landmark(Spot s) => _d.Session is { } x && MarkStore().TryGetValue(MarkKey(x.Map, s), out var w) ? w : BookMark(s.Instruction);

    /// <summary>The sentence's start before a throw: his landmark while the marks are on screen, else the call.</summary>
    string Named(Spot s) => (_phase == Phase.Ready && _view is "learn" or "hints" or "fade" or "nudge" ? Landmark(s) : null) ?? (s.HowFixed ? s.Callout ?? ShortCall(s) : ShortCall(s));   // StandFix.cs: the book's name says jumpthrow

    /// <summary>The picture's sentence: the landmark and the action, null with none.</summary>
    string? PictureMark(Spot s)
    {
        _markPictured = Landmark(s);
        return _markPictured is { } m ? $"{m}: {Action(s)}" : null;
    }

    void MarkRow(Dictionary<string, object?> row, Spot s)
    {
        row["mark"] = Landmark(s) is { } m && _line.StartsWith(m + ":", StringComparison.Ordinal) ? m : null;
        (row["mark_pictured"], _markPictured) = (_markPictured, null);
    }

    // our own say listener, as DrillCore's Chat.cs (which leaves "!" lines alone): CounterStrikeSharp's css_ chat
    // trigger did not fire for the self-test bot's say
    void MarkCommand()
    {
        AddCommandListener("say", Mark);
        AddCommandListener("say_team", Mark);
    }

    HookResult Mark(CCSPlayerController? p, CommandInfo info)
    {
        var said = info.ArgString.Trim().Trim('"').Trim();
        if (p is not { IsValid: true, IsHLTV: false } || !Regex.IsMatch(said, @"^!mark(\s|$)", RegexOptions.IgnoreCase)) return HookResult.Continue;
        if (_d.Session is not { } session || _markSpot is not { } s) return HookResult.Continue;
        var words = MarkWords(said[5..]);
        if (words == "")
        {
            _d.Flash("Type !mark and then your words", 3f);
            return HookResult.Continue;
        }
        MarkStore()[MarkKey(session.Map, s)] = words;
        try { File.WriteAllText(MarksFile, JsonSerializer.Serialize(_marks)); }
        catch (IOException ex) { _d.Trace($"mark not saved: {ex.Message}"); }
        _d.Console($"{s.Label}: your landmark is \"{words}\"");
        _d.Trace($"mark: {s.Label}: {words}");
        // a throw with marks still to be made: its sentence changes now; else no landmark on screen
        var now = _phase == Phase.Ready && Current?.Label == s.Label && Named(s) == words;
        if (now) _line = ThrowLine(s);
        _d.Flash(now ? _line : "Mark saved", 2f);
        return HookResult.Continue;
    }

    /// <summary>Self-test: the bot that plays him names each lineup once, in chat as he would.</summary>
    void TestMark(Spot s)
    {
        if (_testMarked.Add(s.Label)) _d.Me()?.ExecuteClientCommandFromServer($"say \"!mark {TestMarkWords}\"");
    }
}
