// los_s is the first tick the line to the killer is open: 2 of 3 eye traces reach his head, neck and shoulder
// (Seen.cs; Game.Spotted only where the server has no trace). saw_s is when he has him on his screen: the line open
// and the head within ScreenYawDeg sideways and ScreenPitchDeg up or down of his view, or his first hit on him
// (NoteHit; review 1798831481: at Bombsite A the killer was over 53 deg off his view on 13 of 22 reps at the old
// saw_s, half a 16:9 screen). The killer's clock starts at saw_s, or TurnS after los_s if he never turns
// (TradeDrill.Sight.cs Watched). A rep with the line open that never got saw_s ends missed_unseen, the lost one too,
// flashed the way to turn at los_s ("LEFT 55"; "UP 40" where only the height put him off). Every rep row logs
// "los_s", "los_turn" (that way, null: on screen at los_s) and "saw_by" (trace|hit|spotted; null never), coach.tradeseen.
// Review 1797865499 (Bombsite A: a steady 1.1 s from saw_s to first_shot_s, and the rows could not tell a sliver of
// him through a gap from a clear shot walked past): at los_s the row logs "saw_pos" (his feet), "saw_view_off_deg"
// (his view off the killer's head, Cue.cs OffDeg) and "saw_traces_of_3" (how many of the 3 traces were clear: 2 a
// sliver, 3 all of him; a hit's can be fewer; null: no trace on this server), and at his first shot "shot_pos" (his
// feet). Rows only, nothing on screen.
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float ScreenYawDeg = 50f, ScreenPitchDeg = 30f;  // the killer's head within these off his view: on screen
    const float TurnS = 1f;  // never on his screen: the killer's clock starts this long after the line opened

    string? _sawBy, _turn;  // _turn: off his screen when the line opened, "LEFT 55"
    double[]? _sawPos, _shotPos;
    float? _losS, _sawOff;
    int? _sawTraces;

    void ResetSeen() => (_losS, _turn, _sawBy, _sawPos, _shotPos, _sawOff, _sawTraces) = (null, null, null, null, null, null, null);

    /// <summary>Live, each tick (Watch): the line opening, then the first tick he has the killer on his screen, not
    /// on the self-test's staged miss.</summary>
    void WatchSeen()
    {
        if (_sawS != null || _testMiss || _d.Me() is not { } me || Killer() is not { } k) return;
        var trace = Seen.HeadVisible(me, k);
        if (!(trace ?? Game.Spotted(k, me))) return;
        NoteLine();
        if (Turn(me, k) == null) NoteSaw(trace == null ? "spotted" : "trace");
    }

    /// <summary>His first hit on the killer: he saw him, whatever the traces say (OnHurt).</summary>
    void HitSaw()
    {
        if (_sawS == null) NoteSaw("hit");
    }

    void NoteSaw(string by)
    {
        NoteLine();
        (_sawS, _sawBy) = (SinceCue(), by);
    }

    /// <summary>The line to the killer opened (once a rep): when, where he stood, how far off and how clear.</summary>
    void NoteLine()
    {
        if (_losS != null) return;
        _losS = SinceCue();
        if (_d.Me() is not { } me) return;
        (_sawPos, _sawOff) = (Feet(me), OffDeg(me, Killer()));
        _sawYaw = YawOff(me, Killer());  // TradeDrill.Aim.cs: "Look left as you walk"
        _sawTraces = Killer() is { } k ? Seen.ClearTraces(me, k) : null;
        _turn = Turn(me, Killer());
    }

    /// <summary>The way to turn to a killer off his screen now, "LEFT 55"; null when he is on it.</summary>
    static string? Turn(CCSPlayerController me, CCSPlayerController? killer) =>
        Angles(me, killer) is not { } a ? null
        : Math.Abs(a.Left) > ScreenYawDeg ? $"{(a.Left > 0 ? "LEFT" : "RIGHT")} {Math.Abs(a.Left):0}"
        : Math.Abs(a.Up) > ScreenPitchDeg ? $"{(a.Up > 0 ? "UP" : "DOWN")} {Math.Abs(a.Up):0}" : null;

    /// <summary>The killer's clock may start: he is on his screen, or the line has been open TurnS.</summary>
    bool ClockDue => _sawS != null || SinceCue() - _losS >= TurnS;

    /// <summary>The line was open and he never had the killer on his screen.</summary>
    bool Unturned => _sawS == null && _losS != null;

    /// <summary>A missed_unseen's result line: the way to turn, where the line was open.</summary>
    string UnseenText() => _turn ?? "Too slow: never saw him";

    /// <summary>His first shot of the rep: where he stood (OnFire).</summary>
    void NoteShotPos(CCSPlayerController? me) => _shotPos ??= me == null ? null : Feet(me);

    static double[]? Feet(CCSPlayerController p) => p.PlayerPawn.Value?.AbsOrigin is { } o
        ? [Math.Round(o.X, 1), Math.Round(o.Y, 1), Math.Round(o.Z, 1)] : null;

    /// <summary>The row's sight fields: what said he saw him, from where, how far off and how clear (LateFields).</summary>
    Dictionary<string, object?> SeenFields() => new()
    {
        ["los_s"] = _losS, ["los_turn"] = _turn, ["saw_by"] = _sawBy, ["saw_pos"] = _sawPos, ["saw_view_off_deg"] = _sawOff, ["saw_traces_of_3"] = _sawTraces,
        ["shot_pos"] = _shotPos,
    };
}
