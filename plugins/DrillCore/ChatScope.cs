// A reply is shown only in the drill session that asked (idea 1797759620-5, review 1797759620: in the flashes
// session a peeks reply, "Spot 6 CZ: your last win was on the move ...", came up in the middle of a lineup).
//
// coach.drillchat writes each reply as {"text", "session", "drill"}: the session id of the chat row it answers
// (drill = a drill id like "peeks"). chat_out.jsonl is one file per drill folder (Dir), so a reply only waits in
// the folder of the drill it was written for, but that drill's session can end before the reply is read (no
// player in yet, a map change) and a later session of the same drill would print it. So the plugin prints a
// reply only when its session id is this plugin's active session, and a session's start drops what is queued
// from an earlier one. A reply with no session (an old row, or none was up when it was asked) is still printed:
// nothing says it belongs elsewhere. HUD: nothing new; a reply that is not for this session is just not shown.
using System.Text.Json;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    /// <summary>The reply's text when line `l` of chat_out.jsonl is for session `session` (or names none), else null.</summary>
    public static string? ReplyFor(string l, string? session)
    {
        try
        {
            var row = JsonDocument.Parse(l).RootElement;
            if (row.TryGetProperty("session", out var s) && s.ValueKind == JsonValueKind.String
                && s.GetString() is { Length: > 0 } id && id != session) return null;
            var text = row.GetProperty("text").GetString();
            return string.IsNullOrWhiteSpace(text) ? null : text;
        }
        catch (Exception ex) when (ex is JsonException or KeyNotFoundException or InvalidOperationException) { return null; }
    }

    /// <summary>A session starts: the replies still queued from an earlier session go, this session's stay.</summary>
    void DropStaleReplies()
    {
        var f = Path.Combine(Dir, "chat_out.jsonl");
        try
        {
            if (!File.Exists(f)) return;
            var taken = f + ".taken";
            File.Move(f, taken, true);
            var all = File.ReadAllLines(taken).Where(l => l.Trim() != "").ToList();
            var keep = all.Where(l => ReplyFor(l, Session?.Id) != null).ToList();
            File.Delete(taken);
            if (keep.Count > 0) File.AppendAllLines(f, keep);
            if (keep.Count < all.Count) Trace($"chat: dropped {all.Count - keep.Count} queued replies of an earlier session");
        }
        catch (IOException) { }
    }
}
