// NadeDrill self-test speed (e2e 2026-12-22: ~117 reps took ~210 s of play and filled the
// 16-min game-time budget within 1 %, so a slow run timed up in its second blind lap). A staged
// spot's own "tries" (coach.nadetries) moves it on after that many throws, under the session's
// tries: each special copy is thrown only as often as its checks need. And in the self-test the
// result's pause before the next rep is TestPauseS and a smoke at rest is read after TestRestS
// (its smokes never burst, each one waited the whole rest): the game's speed stays as it is (the
// physics under test); so is a counted miss's picture (TestPictureS), the bot's throw (TestThrowS,
// Rush.TestSecs) and its idle rep's pause (TestRestartS). e2e 2026-12-22 (2): still ~90 reps in
// ~124 s of play at ~1.15 s each, these waits about half of a smoke rep's game time. None is ever
// set on his own sessions.
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>Self-test only: throws before this spot moves on (null: the session's tries).</summary>
    [JsonPropertyName("tries")] public int? Tries { get; set; }
}

public sealed partial class Tally
{
    /// <summary>The current spot's own ceiling (Spot.Tries), set as each self-test rep starts.</summary>
    public int Cap { get; set; } = int.MaxValue;
}

public sealed partial class NadeDrill
{
    const float RealPauseS = 2.5f, TestPauseS = 0.2f;
    const float RealRestS = 2f, TestRestS = 0.2f;
    const float RealPictureS = 2f, TestPictureS = 0.5f;

    /// <summary>The result's pause before the next rep (a picture's wait too, Picture.cs).</summary>
    float PauseS => _d.Test ? TestPauseS : RealPauseS;

    /// <summary>The picture held this long (Picture.cs).</summary>
    float PictureS => _d.Test ? TestPictureS : RealPictureS;

    /// <summary>A smoke at rest this long with no burst: read where it rests.</summary>
    float RestS => _d.Test ? TestRestS : RealRestS;

    /// <summary>`s`, its rep starting: its own tries cap the tally's (self-test only).</summary>
    Spot Capped(Spot s)
    {
        _tally!.Cap = s.Tries ?? int.MaxValue;
        return s;
    }
}
