// What a drill keeps across a hot reload of its plugin (tools/peekserver/e2e.py --deploy while
// he plays, kuhy 2026-12-17: "it all works seamlessly"): the drill's State (its tally: which
// spot, reps, counts) goes to state.json whenever it changes, checked with the HUD twice a
// second; the plugin takes it back in OnSession (Kept<T>), for the same session only. So a
// new build picks up at his spot with his counts. The clock is kept apart (clock.json).
using System.Text.Json;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    string _kept = "";

    /// <summary>The drill's state to keep (JSON-able), or null.</summary>
    public Func<object?> State { get; init; } = () => null;

    void Keep()
    {
        if (Session is not { } s || State() is not { } st) return;
        var json = JsonSerializer.Serialize(new { session = s.Id, state = st });
        if (json == _kept) return;
        _kept = json;
        File.WriteAllText(Path.Combine(Dir, "state.json"), json);
    }

    /// <summary>The state kept for this session (a hot reload, a map restart), or null.</summary>
    public T? Kept<T>() where T : class
    {
        if (Session is not { } s) return null;
        try
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(Dir, "state.json")));
            var root = doc.RootElement;
            var kept = root.GetProperty("session").GetString() == s.Id ? root.GetProperty("state").Deserialize<T>() : null;
            Trace(kept == null ? "kept state: none for this session" : $"kept state: back to {root.GetProperty("state")}");
            return kept;
        }
        catch (Exception ex) when (ex is IOException or JsonException or KeyNotFoundException or InvalidOperationException)
        {
            return null;
        }
    }
}
