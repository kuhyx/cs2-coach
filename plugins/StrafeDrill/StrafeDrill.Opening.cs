// The tap-and-click opening is played once a day, not in every session (idea 1798650748-0: on 2026-12-30 an 11 minute
// session played it to its 25 reps; the next one, 3 minutes long and on another map, was 19 opening reps and nothing
// else, 0 reps at the real spots). state.json is only taken back for the same session id, so the day's opening has a
// file of its own, opening.json {Day, Reps, Last, End}, written after every tap rep (those that come back too: the
// window goes on over the sessions, and TapMax counts for the day). A new session of the same day takes it up: ended
// ("clean", "cap"), it starts at the mixed spots, after a cap with the blocks of StrafeDrill.TapBack.cs; cut off, it
// goes on from its last reps. Missing, broken, or of another day: a normal opening.
// The day is session.json's "day", the coach's date at the session's start (as history's "date"), so a session over
// midnight stays on its first day; no "day" (an older coach): nothing is read or written. A hot reload keeps the
// session's own state (Keep.cs, `Before` too) and never reads the file, so no rep counts twice.
// A session under ShortMin minutes ends the opening at half its time (tap_end "time"); the file keeps that as cut off,
// so the day's next session goes on. The length is session.json's "minutes" (none: 10, not short).
// The HUD says nothing new; one console line says why the opening is missing or goes on. Rows: "tap_before".
// A self-test (session "test", or a day that starts with "test": e2e_client.py plays on the live server) has a file of
// its own, opening.test.json. Self-test: two second starts by the code OnSession runs (TestSecondStart).
using System.Text.Json;
using System.Text.Json.Serialization;
using DrillCore;

namespace StrafeDrill;

public sealed partial class Session
{
    [JsonPropertyName("day")] public string? Day { get; set; }
}

public sealed partial class Tally
{
    /// <summary>opening.json; End null: cut off.</summary>
    public sealed record DayOpening(string? Day, int Reps, List<bool>? Last, string? End);

    /// <summary>The day's opening as this session found it (the rows' "tap_before").</summary>
    public sealed record TapBefore([property: JsonPropertyName("reps")] int Reps, [property: JsonPropertyName("end")] string? End);

    /// <summary>Null: no opening earlier today (kept over a hot reload).</summary>
    public TapBefore? Before { get; private set; }

    public DayOpening TapDay(string day) => new(day, TapReps, _tapLast.ToList(), TapEnd is "clean" or "cap" ? TapEnd : null);

    public void TapTake(DayOpening o)
    {
        (TapReps, TapEnd, _tapLast) = (o.Reps, o.End, o.Last!.ToList());
        Before = new(o.Reps, o.End);
    }

    /// <summary>A short session's half: the opening ends here, if it has not.</summary>
    public void TapCut() => TapEnd ??= "time";
}

public sealed partial class StrafeDrill
{
    const float ShortMin = 5f;

    bool _openSaid;

    string OpeningFile => Path.Combine(_d.Dir, _d.Test || _d.Session?.Day?.StartsWith("test") == true ? "opening.test.json" : "opening.json");

    /// <summary>OnSession, no state of this session: the day's opening goes on, or is over.</summary>
    void OpeningTake()
    {
        _openSaid = false;
        if (_tally == null || _d.Session?.Day is not { Length: > 0 } day) return;
        try
        {
            if (JsonSerializer.Deserialize<Tally.DayOpening>(File.ReadAllText(OpeningFile)) is not { Reps: > 0, Last.Count: <= TapWindow } o
                || o.Day != day || o.End is not (null or "clean" or "cap")) return;
            _tally.TapTake(o);
        }
        catch (Exception e) when (e is IOException or JsonException or UnauthorizedAccessException) { return; }  // a normal opening
        if (_tally.TapEnd == null) return;
        _tally.Skip();  // the first spot by weight, as after an opening
        _tally.TowardWait = _d.Test ? 0 : _rng.Next(0, 3);
    }

    /// <summary>After each tap rep (its state is in state.json by then).</summary>
    void OpeningKeep()
    {
        if (_tally == null || _d.Session?.Day is not { Length: > 0 } day) return;
        try { File.WriteAllText(OpeningFile, JsonSerializer.Serialize(_tally.TapDay(day))); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { _d.Trace("opening.json: " + e.Message); }
    }

    /// <summary>Half of a session under ShortMin minutes is over.</summary>
    public static bool HalfOver(float minutes, double secondsLeft) => minutes is > 0 and < ShortMin && secondsLeft <= minutes * 30;

    /// <summary>An opening's rep ended: the last one in a short session?</summary>
    void OpeningHalf()
    {
        if (_d.Session is { } s && _d.Started != null && HalfOver(s.Minutes, _d.SecondsLeft())) _tally?.TapCut();
    }

    /// <summary>Every rep's start: once, with him in, why there is no opening or a shorter one.</summary>
    void OpeningSay()
    {
        TestSecondStart();
        if (_openSaid || _d.Me() == null) return;
        _openSaid = true;
        if (_tally?.Before is not { } b || _d.Started != null && !_d.Test) return;  // a hot reload: said before
        _d.Console(b.End == null ? $"tap and click goes on from rep {b.Reps} of an earlier session today"
            : $"no tap and click opening: today's ended {(b.End == "cap" ? "at its most" : "clean")} after {b.Reps} reps in an earlier session");
    }

    /// <summary>Self-test: the session as a second one of the day finds it, after the second opening's first rep (cut
    /// off) and after its clean end: nothing of the opening but what the file has. The test's other counts stay.</summary>
    void TestSecondStart()
    {
        if (!_d.Test || _d.Session is not { } s || _tally is not { TapRetried: true, Reps: 0 } old) return;
        if (old is not ({ Before: null, TapReps: 1, TapEnd: null } or { Before: { End: null }, TapEnd: "clean" })) return;
        _tally = new Tally(s.Spots.Count, null, s.Spots.Select(x => x.Start).ToArray());
        _tally.Load(old.Save() with { TapReps = 0, TapLast = new(), TapEnd = null, TapBack = null, Before = null });
        OpeningTake();
        Regone();
        _d.Trace($"test: a second start today, the opening as kept: {_tally.Before}");
        TestOnce();
    }
}
