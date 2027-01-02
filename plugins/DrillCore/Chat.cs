// What he writes in chat during a drill goes to Claude, and Claude answers in chat (kuhy,
// 2026-12-18, after two "dear claude ..." lines in the utility drill reached nobody: "claude should
// always react and make a note of what I wrote in chat messages during drills", "it would be cool
// if it also REPLIED to me when I write something").
//
// His say / say_team (not a "!" or "/" command, not a bot's but the e2e's probe): a row {"event": "chat", "text", "hud"}
// in results.jsonl (the session review reads it), the same line in chat_in.jsonl for
// coach.drillchat, and "[Claude] got it" in his chat. coach.drillchat asks Claude and writes the
// answer to chat_out.jsonl as {"text", "session", "drill"} (ChatScope.cs: only this session's are printed); polled every second, each is printed in his chat.
//
// Exactly one drill answers (review 1797757861: every loaded drill plugin printed "got it", 6 times
// for one "test"): a claim file (csgo/chat_claim) picks the drill with a session, else the first other. Chat fades during reps, so the HUD's result line is borrowed
// (ChatHud.cs): "Claude: thinking…" till he moves, then the answer's start on one line between reps. And the
// next rep waits for a movement key once he chatted (ChatHeld), so none starts while he reads.
// A message with no letter or digit (ChatWords.cs) is only noted in the rows: no ack, reply or hold.
using System.Text.Json;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Commands;
using CounterStrikeSharp.API.Modules.Utils;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    public Action Chatted { get; init; } = () => { };   // the drill is told once this plugin took his line
    // The bot e2e's chat line (coach.chatprobe), said by the bot that plays him: "...nosession" takes the
    // no-session way even in the drill with a session. A probe neither voids nor holds a rep.
    public const string Probe = "e2e chat probe", ProbeNoSession = "nosession", ProbeReply = "e2e reply ";
    const int ChatLine = 110;   // CS2's chat wraps badly: a reply goes out in lines of about this

    void LoadChat()
    {
        _p.AddCommandListener("say", Said);
        _p.AddCommandListener("say_team", Said);
        _p.RegisterListener<Listeners.OnTick>(ChatTick);   // ChatHud.cs: a movement key ends the hold; ChatTurn.cs
    }

    HookResult Said(CCSPlayerController? p, CommandInfo info)
    {
        if (p is not { IsValid: true, IsHLTV: false }) return HookResult.Continue;
        var text = info.ArgString.Trim().Trim('"').Trim();
        if (text == "" || text[0] is '!' or '/') return HookResult.Continue;
        if (p.IsBot && !text.StartsWith(Probe, StringComparison.Ordinal) && !(Test && !ChatWords.Has(text))) return HookResult.Continue;
        var wait = p.IsBot && text.EndsWith(ProbeNoSession, StringComparison.Ordinal);
        // Exactly one plugin takes the line, a session or not (kuhy, 2026-12-20, the third time: "I WANT EXACTLY
        // ONE ALWAYS"): the one with this map's session claims it now; the rest wait a frame and the first of them
        // claims it only if nobody did (no drill loaded: still one answer, not none).
        var key = $"{Server.TickCount}|{p.Slot}|{text}";
        if (Session != null && !wait) Take(p, key, text);
        else Server.NextFrame(() => Take(p, key, text));
        return HookResult.Continue;
    }

    string ClaimFile => Path.Combine(Path.GetDirectoryName(Dir)!, "chat_claim");

    /// <summary>True for the first plugin to claim line `key` (csgo/chat_claim, beside every drill's folder):
    /// it alone passes the line on. The say listeners and NextFrame run one after another on the game thread.</summary>
    public static bool Claim(string file, string key)
    {
        try
        {
            if (File.Exists(file) && File.ReadAllText(file) == key) return false;
            File.WriteAllText(file, key);
        }
        catch (IOException)
        {
            // an unwritable claim: this plugin answers rather than nobody
        }
        return true;
    }

    void Take(CCSPlayerController p, string key, string text)
    {
        if (!p.IsValid || !Claim(ClaimFile, key)) return;
        var hud = "";
        try { hud = HudBody(); }
        catch (Exception ex) when (ex is InvalidOperationException or NullReferenceException) { }
        Row(new Dictionary<string, object?> { ["event"] = "chat", ["text"] = text, ["hud"] = hud });
        if (!ChatWords.Has(text))
        {
            Trace($"chat with no words, noted only: {text}");
            if (!p.IsBot) Chatted();   // he had the chat box open: a rep he typed in is still void
            return;
        }
        var line = new Dictionary<string, object?>
        {
            ["t"] = DrillKit.Now(), ["drill"] = _p.ModuleName, ["session"] = Session?.Id, ["map"] = Session?.Map,
            ["text"] = text, ["hud"] = hud,
        };
        Bugged(p, text, hud, line);   // Bug.cs: a problem he names gets his pawn and a bug row
        try
        {
            File.AppendAllText(Path.Combine(Dir, "chat_in.jsonl"), JsonSerializer.Serialize(line) + "\n");
            p.PrintToChat($" {ChatColors.Green}[Claude]{ChatColors.Default} got it, answering in a moment");
            if (!p.IsBot) Asked();
        }
        catch (IOException ex)
        {
            Trace($"chat not passed on: {ex.Message}");
        }
        Trace($"chat: {text}");
        if (!p.IsBot) Chatted();
    }

    /// <summary>In a self-test, the line waiting in chat_probe is said by the bot that plays him.</summary>
    void Probed()
    {
        var f = Path.Combine(Dir, "chat_probe");
        if (!Test || !File.Exists(f) || Me() is not { } me) return;
        try
        {
            var text = File.ReadAllText(f).Trim();
            File.Delete(f);
            me.ExecuteClientCommandFromServer($"say \"{text}\"");
        }
        catch (IOException) { }
    }

    /// <summary>chat_out.jsonl: Claude's answers, each printed in his chat, then the file goes.</summary>
    void PollChat()
    {
        Probed();
        PollSwitches();   // Switch.cs: before the reply that says so
        var f = Path.Combine(Dir, "chat_out.jsonl");
        if (!File.Exists(f) || Me() is not { } me) return;
        string[] lines;
        try
        {
            var taken = f + ".taken";
            File.Move(f, taken, true);
            lines = File.ReadAllLines(taken);
            File.Delete(taken);
        }
        catch (IOException) { return; }
        foreach (var l in lines.Where(l => l.Trim() != ""))
        {
            if (ReplyFor(l, Session?.Id) is not { } text) continue;   // ChatScope.cs: only this session's replies
            Trace($"chat reply: {text}");
            if (!text.StartsWith(ProbeReply)) Answered(text);   // a probe's reply stays off the HUD: it covered a drill's cue
            foreach (var part in Wrap(text, ChatLine))
                me.PrintToChat($" {ChatColors.Green}[Claude]{ChatColors.Default} {part}");
        }
    }

    /// <summary>`text` in lines of at most about `n` characters, broken at spaces.</summary>
    public static List<string> Wrap(string text, int n)
    {
        var out_ = new List<string>();
        var cur = "";
        foreach (var w in text.Split(' ', StringSplitOptions.RemoveEmptyEntries))
        {
            if (cur != "" && cur.Length + 1 + w.Length > n)
            {
                out_.Add(cur);
                cur = "";
            }
            cur = cur == "" ? w : cur + " " + w;
        }
        if (cur != "") out_.Add(cur);
        return out_;
    }
}
