// What a drill keeps across a hot reload of its plugin (tools/peekserver/e2e.py --deploy while
// he plays, kuhy 2026-12-17: "it all works seamlessly"): the drill's State (its tally: which
// spot, reps, counts) goes to state.json whenever it changes, checked with the HUD twice a
// second, before each row (Drill.Row: a rep's row is never on disk before its tally) and in the
// plugin's Unload (Unloaded: CounterStrikeSharp unloads between frames, so a rep's changes after
// its row, peeks' Next, are in too): the old build, unloaded a frame after a rep, leaves that rep
// counted and the new one never judges it twice (flow's e2e logged stop 1 twice, peeks' run 2,
// 2026-12-22); the plugin takes it back in OnSession
// (Kept<T>), for the same session only. So a new build picks up at his spot with his counts. Its
// next Keep writes took.json: the state it took back and the state it runs with (the e2e's check).
// The clock is kept apart (clock.json).
using System.Text.Json;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    string _kept = "";
    string? _took;  // the state Kept<T> took back (JSON, "null": none) till the next Keep writes took.json

    /// <summary>The drill's state to keep (JSON-able), or null.</summary>
    public Func<object?> State { get; init; } = () => null;

    void Keep()
    {
        if (Session is not { } s || State() is not { } st) return;
        var json = JsonSerializer.Serialize(new { session = s.Id, state = st });
        if (_took is { } took)
            File.WriteAllText(Path.Combine(Dir, "took.json"), $"{{\"session\":{JsonSerializer.Serialize(s.Id)},\"took\":{took},\"state\":{JsonSerializer.Serialize(st)}}}");
        _took = null;
        if (json == _kept) return;
        _kept = json;
        File.WriteAllText(Path.Combine(Dir, "state.json"), json);
    }

    /// <summary>Every plugin calls it first in Unload: its state as the rep left it, for the new build (a hot reload).</summary>
    public void Unloaded() => Keep();

    /// <summary>The state kept for this session (a hot reload, a map restart), or null.</summary>
    public T? Kept<T>() where T : class
    {
        if (Session is not { } s) return null;
        try
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(Dir, "state.json")));
            var root = doc.RootElement;
            var kept = root.GetProperty("session").GetString() == s.Id ? root.GetProperty("state").Deserialize<T>() : null;
            _took = kept == null ? "null" : root.GetProperty("state").GetRawText();
            Trace(kept == null ? "kept state: none for this session" : $"kept state: back to {root.GetProperty("state")}");
            return kept;
        }
        catch (Exception ex) when (ex is IOException or JsonException or KeyNotFoundException or InvalidOperationException)
        {
            _took = "null";
            return null;
        }
    }
}
