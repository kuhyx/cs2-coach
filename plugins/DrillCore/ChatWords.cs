// A chat message with no words, and a reply's one line on the HUD (idea 1798457114-5, review 1798457114: he sent a
// single backslash and got "got it", 11 s of "Claude: thinking…" over the drill's sentence and a 46-character
// reply on two HUD lines). No letter or digit in any script: noted in the rows, no ack, reply or hold (Chat.cs;
// coach.chatwords has the same rule). A reply on the HUD is one line that ends at a word (ChatHud.cs).
using System.Text;

namespace DrillCore;

public static class ChatWords
{
    public const string InChat = "the answer is in your chat";   // nothing of the reply makes sense that short
    // words a cut sentence must not end on
    static readonly HashSet<string> Weak = new((
        "a an the to of in on at by for from with and or but so if when while because as than then into onto until " +
        "is are was your my its").Split(' '));

    /// <summary>`text` has a letter or a digit, in any script.</summary>
    public static bool Has(string text) => text.EnumerateRunes().Any(Rune.IsLetterOrDigit);

    /// <summary>The first sentence of `text` in at most `n` characters: whole, else cut with "…" at a comma, colon
    /// or semicolon in the room's second half, else at a word that can end it; InChat when under two words are left.</summary>
    public static string Short(string text, int n)
    {
        var line = Sentence.First(text);
        if (line == "") return InChat;
        if (line.Length <= n) return line;
        var words = line.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        string To(int k) => string.Join(' ', words[..k]);
        var fit = 0;
        while (fit < words.Length && To(fit + 1).Length < n) fit++;   // under n: room for the "…"
        var clause = fit;
        while (clause > 0 && !(words[clause - 1][^1] is ',' or ';' or ':' && To(clause).Length >= n / 2)) clause--;
        if (clause > 0) fit = clause;
        while (fit > 0 && (Weak.Contains(words[fit - 1].ToLowerInvariant()) || words[fit - 1] is "-" or "–" or "·")) fit--;
        return fit < 2 ? InChat : To(fit).TrimEnd(',', ';', ':') + "…";
    }
}
