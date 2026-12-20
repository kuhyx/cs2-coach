// What he writes in chat during a drill goes to Claude, and Claude answers in chat (kuhy,
// 2026-12-18, after two "dear claude ..." lines in the utility drill reached nobody: "claude should
// always react and make a note of what I wrote in chat messages during drills", "it would be cool
// if it also REPLIED to me when I write something").
//
// His say / say_team (not a "!" or "/" command, not a bot's): a row {"event": "chat", "text", "hud"}
// in results.jsonl (the session review reads it), the same line in chat_in.jsonl for
// coach.drillchat, and "[Claude] got it" in his chat. coach.drillchat asks Claude and writes the
// answer to chat_out.jsonl as {"text"}; polled every second, each is printed in his chat.
//
// Only the drill with a session answers (review 1797757861: every loaded drill plugin printed "got
// it", 6 times for one "test"). Chat fades during reps, so the HUD's result line is borrowed
// (ChatHud.cs): "Claude: thinking…" until the answer, then its first 110 characters for 6 s. And the
// next rep waits for a movement key once he chatted (ChatHeld), so none starts while he reads.
using System.Text.Json;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Commands;
using CounterStrikeSharp.API.Modules.Utils;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    const int ChatLine = 110;   // CS2's chat wraps badly: a reply goes out in lines of about this

    void LoadChat()
    {
        _p.AddCommandListener("say", Said);
        _p.AddCommandListener("say_team", Said);
        _p.RegisterListener<Listeners.OnTick>(ChatTick);   // ChatHud.cs: the hold ends on a movement key
    }

    HookResult Said(CCSPlayerController? p, CommandInfo info)
    {
        if (p is not { IsValid: true, IsBot: false, IsHLTV: false } || Session == null) return HookResult.Continue;
        var text = info.ArgString.Trim().Trim('"').Trim();
        if (text == "" || text[0] is '!' or '/') return HookResult.Continue;
        var hud = "";
        try { hud = HudBody(); }
        catch (Exception ex) when (ex is InvalidOperationException or NullReferenceException) { }
        Row(new Dictionary<string, object?> { ["event"] = "chat", ["text"] = text, ["hud"] = hud });
        var line = new Dictionary<string, object?>
        {
            ["t"] = DrillKit.Now(), ["drill"] = _p.ModuleName, ["session"] = Session?.Id, ["map"] = Session?.Map,
            ["text"] = text, ["hud"] = hud,
        };
        try
        {
            File.AppendAllText(Path.Combine(Dir, "chat_in.jsonl"), JsonSerializer.Serialize(line) + "\n");
            p.PrintToChat($" {ChatColors.Green}[Claude]{ChatColors.Default} got it, answering in a moment");
            Asked();
        }
        catch (IOException ex)
        {
            Trace($"chat not passed on: {ex.Message}");
        }
        Trace($"chat: {text}");
        return HookResult.Continue;
    }

    /// <summary>chat_out.jsonl: Claude's answers, each printed in his chat, then the file goes.</summary>
    void PollChat()
    {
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
            string? text;
            try { text = JsonDocument.Parse(l).RootElement.GetProperty("text").GetString(); }
            catch (Exception ex) when (ex is JsonException or KeyNotFoundException or InvalidOperationException) { continue; }
            if (string.IsNullOrWhiteSpace(text)) continue;
            Trace($"chat reply: {text}");
            Answered(text);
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
