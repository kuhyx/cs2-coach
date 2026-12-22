// PeekReplay: a chat message voids the rep (idea 1797867216-3; review 1797867216: his two messages came during
// spot 5, the rep just before the first ran 9 s with no input and ended 38 ms before it, the next one was a loss
// after 17 s idle that began 1.1 s after the second, and both sat in that spot's history while he typed).
// DrillCore's Said tells the drill once it takes his line (Drill.Chatted): a running rep is cancelled with no win and
// no loss (Restart, no row), and a no-input rep (none since it began, or none in its last IdleS) that ended at most
// VoidS before the message, or while he has been paused since, is dropped: Progress goes back to its Place (the
// spot, its last 3, the lap) and the row {"event": "void", "why": "chat", "running", "void_rep_gt", "void_label",
// "void_result"} names it, so coach.peekvoid.fold leaves its result row out of every reading of the session. The
// next rep waits for his movement key (DrillCore ChatHeld, its "Chat sent" sentence; nothing new on screen) and
// is the same spot again. Self-test: a plain loss or timeout whose result came before in the session (no staged
// case) is voidable, and 0.3 s into the next rep ChatVoid runs as if he chatted (coach.peekvoid.checks); if none was once
// every other case is covered, the session goes on and its next rep, an extra one, is voidable whatever it is
// (TestVoidDone); after a hot reload TestRead takes the results and any void so far from the session's rows.
using System.Text.Json;
using CounterStrikeSharp.API;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float VoidS = 5f;  // a no-input rep that ended this long before his message is dropped
    static readonly string[] TestVoid = { "lost", "spray_miss", "timeout_hit", "timeout_noshot", "timeout_missed" };

    sealed record Voidable(Progress.Saved Before, object? Gt, string Label, string Result, float End);

    Progress.Saved? _placedAt;     // Progress at this rep's Place, before its result
    Voidable? _voidable;           // the last rep, if he gave no input near its end
    int _testChat;                 // self-test: 0 none yet, 1 the last rep is voidable, 2 the void is staged
    readonly HashSet<string> _testResults = new();  // self-test: results seen this session
    bool _testRead;                // self-test: the session's rows so far read (TestRead)
    bool _testVoidRest;            // self-test: every other case covered, no void yet: the next rep is voidable
    bool _testVoided;              // self-test: the staged void's row was written

    /// <summary>Place (RepAway): Progress before this rep's result; the self-test's staged chat 0.3 s in.</summary>
    void ChatPlace()
    {
        _placedAt = _progress?.Save();
        if (_testChat != 1) return;
        _testChat = 2;
        AddTimer(0.3f, ChatVoid);
    }

    /// <summary>BigEnd, before its row: this rep can be dropped by a chat if he gave no input near its end.</summary>
    void ChatEnded(Dictionary<string, object?> row)
    {
        var now = Server.CurrentTime;
        var result = (string)row["result"]!;
        if (_d.Test) TestRead();
        var test = _d.Test && _testChat == 0 && TestVoidable(row, result);
        _testResults.Add(result);
        if (test) _testChat = 1;
        _voidable = _placedAt is { } k && (test || !_gave || now - _inputAt >= IdleS)
            ? new Voidable(k, row.GetValueOrDefault("rep_gt"), (string)row["label"]!, result, now) : null;
    }

    /// <summary>Self-test: a plain loss or timeout, no staged case in it (nor a spot TestHead broke), seen before.</summary>
    bool TestVoidable(Dictionary<string, object?> row, string result) => _testVoidRest ||
        _progress is { } p && p.Tries.Sum() >= 3 && !_testBroke.Contains((p.Lap, p.Current)) && TestVoid.Contains(result) && _testResults.Contains(result)
        && row["counted"] is not true && row["hint"] is not true && !row.Any(x => x.Key.StartsWith("test_") && x.Key != "test_counter" && x.Value is true);  // (test_counter only tells a
    // swing win counter-strafed; on the swing spot it is on every row after its refused win: e2e 2026-12-22, no void)

    /// <summary>Self-test, TestCovered once every other case is: true if the void was staged, else the session
    /// goes on (e2e 2026-12-22, session 1797963894: hints and staged cases took every loss, then the bot won all).</summary>
    bool TestVoidDone()
    {
        if (_testVoided) return true;
        if (_testChat == 0) _d.Trace("self-test: no rep was voidable yet: the next one is, an extra rep");
        return !(_testVoidRest = true);
    }

    /// <summary>Self-test, once per load: the session's results so far and whether a void was staged (a hot
    /// reload keeps neither), so a reload does not hide what came before it.</summary>
    void TestRead()
    {
        if (_testRead || _d.Session is not { } s) return;
        _testRead = true;
        foreach (var line in ReadRows())
            try
            {
                var r = JsonDocument.Parse(line).RootElement;
                if (r.ValueKind != JsonValueKind.Object || Str(r, "session") != s.Id) continue;
                if (Str(r, "event") == "void") { _testChat = 2; _testVoided = true; }
                else if (Str(r, "result") is { } res) _testResults.Add(res);
            }
            catch (JsonException) { }  // a torn line
    }

    /// <summary>Drill.Chatted: he sent a chat line. The running rep goes, with no result; a no-input rep just
    /// before it is dropped. The next rep (the same spot) waits for his move (ChatHeld in StartRep).</summary>
    void ChatVoid()
    {
        if (_progress == null || _phase is Phase.Done or Phase.Idle) return;
        var now = Server.CurrentTime;
        var running = _phase is Phase.Replay or Phase.Fight ? Current?.Label : null;
        var drop = _voidable is { } v && (now - v.End <= VoidS || (_phase == Phase.Wait && _awayFrom <= v.End)) ? v : null;
        _voidable = null;
        if (running == null && drop == null) return;
        if (running != null) HideHint();
        if (drop != null) _progress.Load(drop.Before);
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "void", ["why"] = "chat", ["running"] = running,
            ["void_rep_gt"] = drop?.Gt, ["void_label"] = drop?.Label, ["void_result"] = drop?.Result,
        });
        if (drop != null) _biasKey = _firstKey = _offMap = null;  // the running means read the rows again, without it
        _testVoided = _d.Test;
        _d.Trace($"chat: rep void (running {running ?? "none"}, dropped {drop?.Result ?? "none"})");
        if (running != null) Restart(skip: false);
    }

    /// <summary>ReadRows: the lines without the result rows a later void row names (session, rep_gt), as
    /// coach.peekvoid.fold, so the spot's running means (bias, first_avg, sight_avg) leave a dropped rep out.</summary>
    static string[] Folded(string[] lines)
    {
        if (!lines.Any(l => l.Contains("\"void_rep_gt\""))) return lines;
        var last = new Dictionary<string, int>();
        var keys = new string?[lines.Length];
        for (var i = 0; i < lines.Length; i++)
        {
            try
            {
                var r = JsonDocument.Parse(lines[i]).RootElement;
                if (r.ValueKind != JsonValueKind.Object) continue;
                if (Str(r, "event") == "void" && Num(r, "void_rep_gt") is { } v) last[$"{Str(r, "session")}|{v}"] = i;
                else if (Str(r, "result") != null && Num(r, "rep_gt") is { } g) keys[i] = $"{Str(r, "session")}|{g}";
            }
            catch (JsonException) { }  // a torn line: left as it is
        }
        return lines.Where((_, i) => !(keys[i] is { } k && last.TryGetValue(k, out var j) && i < j)).ToArray();
    }
}
