// The anti-rage skip, the same in every drill (kuhy, 2026-12-19: "we need some anti rage measure for
// when claude comes up with bullshit undoable drills, somethuing like "skip this specific subdrill ina
// drill" this shit happens in peek drills and in trade yoru mate drills which have the bot just runnign
// awya from the player buty it might be happening on toher drills too"): chat !skip [why] (or F9) ends
// the spot he is on at once. No rep, no loss, no score: the drill's OnSkip drops the spot from its
// rotation for the session and goes on to the next. The row {"event": "skip", "skipped": 1-based spot,
// "label", "key", "reason"} goes to results.jsonl (the session review reads it) and to skipped.jsonl,
// which coach.skipped copies into data/skipped_spots.jsonl, so every later session builds without it.
using System.Text.Json;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Commands;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    readonly SortedSet<int> _gone = new();

    /// <summary>The spots (0-based) he skipped in this session, for the drill's OnSession to drop again after a hot reload.</summary>
    public IReadOnlyCollection<int> Gone => _gone;
    /// <summary>The spot he is on now (0-based index into the session's spots, its label, whether its rep is on), null: none is running.</summary>
    public Func<(int Index, string Label, bool Live)?> SkipSpot { get; init; } = () => null;
    /// <summary>Drop that spot for the session and go on to the next; false: it is the last one left, not dropped.</summary>
    public Func<int, bool> OnSkip { get; init; } = _ => false;

    void LoadSkip() => _p.AddCommand("css_skip", "!skip [why]: this spot never comes back", (p, info) => Skip(p, info.ArgString));

    /// <summary>This session's skipped spots, by key: the coach writes session.json anew mid-session (a restart), and
    /// then without them, so an old index would drop another spot. No keys (flow): by index.</summary>
    void LoadGone()
    {
        _gone.Clear();
        _testReps = 0;
        if (Session is not { } s) return;
        _gone.UnionWith(s.Gone);
        try
        {
            foreach (var l in File.ReadLines(Path.Combine(Dir, "skipped.jsonl")))
            {
                using var doc = JsonDocument.Parse(l);
                var r = doc.RootElement;
                if (r.GetProperty("session").GetString() != s.Id) continue;
                var key = r.GetProperty("key").GetString();
                if (string.IsNullOrEmpty(key)) _gone.Add(r.GetProperty("index").GetInt32());
                else for (var i = 0; i < s.Keys.Count; i++) if (s.Keys[i] == key) _gone.Add(i);
            }
        }
        catch (Exception ex) when (ex is IOException or JsonException or KeyNotFoundException or InvalidOperationException)
        {
            // none yet, or a half-written line: the rest stand
        }
    }

    /// <summary>How long "SKIPPED" is his one sentence (a flash hides the drill's own text, a cue too).</summary>
    public const float SkippedS = 2f;

    int _testReps;

    /// <summary>The self-test's one !skip, after session "test_skip" rep rows, once the next spot runs (Row calls it).</summary>
    void TestSkip(Dictionary<string, object?> fields, int tries = 20)
    {
        if (!Test || Session is not { TestSkip: > 0 } s || _gone.Count > 0 || (tries == 20 && (!fields.ContainsKey("result") || ++_testReps != s.TestSkip))) return;
        _p.AddTimer(0.5f, () =>
        {
            if (_gone.Count > 0 || Session != s) return;
            if (SkipSpot() is null) { if (tries > 0) TestSkip(fields, tries - 1); return; }
            Skip(null, "e2e self-skip");
        }, CounterStrikeSharp.API.Modules.Timers.TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>The end of the label of the self-test's staged spot to skip (coach.skipped.stage), and how far into a rep.</summary>
    const string SkipMe = " (skip me)";
    const float SkipMeS = 0.3f;
    float? _liveAt;
    public static bool IsSkipMe(string label) => label.EndsWith(SkipMe, StringComparison.Ordinal);

    /// <summary>The self-test's one !skip of that spot: mid-rep, as he does it, and after the e2e's hot reload.</summary>
    void PollTestSkip()
    {
        if (!TookOver || _gone.Count > 0 || SkipSpot() is not { Live: true } at || !IsSkipMe(at.Label))
        {
            _liveAt = null;
            return;
        }
        _liveAt ??= Server.CurrentTime;
        if (Server.CurrentTime >= _liveAt + SkipMeS) Skip(null, "e2e self-skip");
    }

    /// <summary>The skip: `why` is what he typed after it.</summary>
    public void Skip(CCSPlayerController? p, string why)
    {
        if (Session is not { } s) return;  // every drill plugin hears it: only the one with a session acts
        if (SkipSpot() is not { } at)
        {
            Console("!skip: no spot is running right now");
            return;
        }
        if (!OnSkip(at.Index))
        {
            Flash("LAST SPOT LEFT", 3f);
            return;
        }
        _gone.Add(at.Index);
        var key = at.Index < s.Keys.Count ? s.Keys[at.Index] : "";
        var row = new Dictionary<string, object?>
        {
            ["event"] = "skip", ["skipped"] = at.Index + 1, ["label"] = at.Label, ["key"] = key,
            ["reason"] = why.Trim().Trim('"').Trim(),
        };
        Row(row);
        var line = new Dictionary<string, object?>
        {
            ["t"] = DrillKit.Now(), ["drill"] = _p.ModuleName, ["session"] = s.Id, ["map"] = s.Map, ["index"] = at.Index,
            ["label"] = at.Label, ["key"] = key, ["reason"] = row["reason"],
        };
        try
        {
            File.AppendAllText(Path.Combine(Dir, "skipped.jsonl"), JsonSerializer.Serialize(line) + "\n");
        }
        catch (IOException ex)
        {
            Trace($"skip not written: {ex.Message}");
        }
        Trace($"skipped spot {at.Index + 1} {at.Label}: {row["reason"]}");
        Console($"skipped{(key == "" ? "" : " for good")}: {at.Label}");
        Flash(key == "" ? "SKIPPED" : "SKIPPED FOR GOOD", SkippedS);
    }
}
