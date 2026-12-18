// The session's clock, counted the coach's way (kuhy, 2026-12-18: "minutes and time should ALWAYS
// be counted EVERYWHERE the SAME WAY, on map, on progress view ... use THE SAME EXACT LOGIC
// EVERYWHERE"). The coach logs a session once all its minutes were active (minutes with his input
// on the map, coach.practice evidence "active_min"); a wall clock from the first rep ran out while
// some of them were idle, so the map said 0:00 and the app still wanted minutes.
//
// The coach writes played.json in Dir each tick (coach.serverdrills.clock, every 15 s):
//   {"session", "active_min", "before" (active minutes before "minute"), "minute" (unix minute), "t"}
// Time left: his minutes less the active ones before that minute, less the time since it began
// (as if he plays on: the clock runs smoothly, and goes back up once an idle minute is not
// counted). Time up: the coach counts them all. No file for this session, a stale one (the coach
// gone) or a self-test (no key log): the wall clock from the first rep, as before; a self-test's in game
// time (Server.CurrentTime: its host_timescale, the e2e under a minute, kuhy 2026-12-18; a loaded test
// server runs slower than that, so not the wall clock times it).
using System.Text.Json;
using System.Text.Json.Serialization;

namespace DrillCore;

/// <summary>played.json: what the coach counted of the running session.</summary>
public sealed class Played
{
    [JsonPropertyName("session")] public string Session { get; set; } = "";
    [JsonPropertyName("active_min")] public int ActiveMin { get; set; }
    [JsonPropertyName("before")] public int Before { get; set; }
    [JsonPropertyName("minute")] public long Minute { get; set; }
    [JsonPropertyName("t")] public double T { get; set; }
}

public sealed partial class Drill<TSession>
{
    const double PlayedStale = 120;  // the coach writes every 15 s; older: it is gone, the wall clock
    Played? _played;
    double _playedRead = double.MinValue;

    /// <summary>The coach's count for this session, if fresh (read at most every 2 s).</summary>
    Played? Counted()
    {
        if (Session is not { } s || Test) return null;
        var now = DrillKit.Now();
        if (now - _playedRead >= 2)
        {
            _playedRead = now;
            try
            {
                _played = JsonSerializer.Deserialize<Played>(File.ReadAllText(Path.Combine(Dir, "played.json")));
            }
            catch (Exception e) when (e is IOException or JsonException or UnauthorizedAccessException)
            {
                _played = null;
            }
        }
        return _played is { } p && p.Session == s.Id && now - p.T < PlayedStale ? p : null;
    }

    /// <summary>The session's minutes are up: all active, as the coach counts them (else counted
    /// from the first rep).</summary>
    public bool TimeUp() => Session != null && Started != null
        && (Counted() is { } p ? p.ActiveMin >= Session.Minutes : SecondsLeft() <= 0);

    public double SecondsLeft() => Counted() is { } p
        ? Session!.Minutes * 60 - 60.0 * p.Before - (DrillKit.Now() - 60.0 * p.Minute)
        : (Session?.Minutes ?? 0) * 60 - (Started is not { } t0 ? 0
            : Test && _startedGt is { } g ? CounterStrikeSharp.API.Server.CurrentTime - g : DrillKit.Now() - t0);
}
