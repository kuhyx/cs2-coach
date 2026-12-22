// StrafeFlow: harder once he's consistent (review 1797520644: with fixed 0.5-1.2 s runs and a 0.7 s
// rest, a player at 80 % reacts to an easy rhythm; real peeks are shorter and come back to back).
// Three levels:
//   normal  stop within 0.15 s, run 0.2-0.8 s at speed, 0.7 s rest (0.5-1.2 s from the cue before
//           review 1797522918, StrafeFlow.Miss.cs)
//   fast    stop within 0.12 s, run 0.3-0.8 s at speed, 0.7 s rest
//   chain   as fast, but no rest: the next cue comes straight after the judgement, the other way
//           (a jiggle/peek), unless he is ChainFarU from his start, then back toward it
// At every level the run counts from when he first reaches AtSpeed of the gun's run speed, not
// from the cue: 0.3 s from the cue is less than his reaction plus the ~0.27 s it takes to reach
// 0.8 x 215 u/s, so most stops would be no_move. Never at speed: the cue again (StrafeFlow.Miss.cs).
// Up a level (max chain) when his last Session.Up stops at this level (coach: 20) are >= 80 % clean:
// the window and his streak start over, an {"event": "level"} row, a HUD flash. The coach starts
// him on his last level and gives his all-time best streak per level (Session.Bests); each stop row
// says its level, its name, that level's best ("level_best") and the gap from the last judgement
// to its cue ("gap_ms": ~0 in chain).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace StrafeFlow;

public sealed partial class StrafeFlow
{
    sealed record Lvl(string Name, float StopS, float MinS, float MaxS, float RestS, bool Chain)
    {
        public string Title => char.ToUpperInvariant(Name[0]) + Name[1..];
    }

    static readonly Lvl[] Levels =
    {
        new("normal", 0.15f, 0.2f, 0.8f, 0.7f, false),
        new("fast", 0.12f, 0.3f, 0.8f, 0.7f, false),
        new("chain", 0.12f, 0.3f, 0.8f, 0f, true),
    };

    const float ChainFarU = 150f;  // chain: this far from his start, the next cue goes back toward it

    float? _judgedAt;  // the last judgement (null: none since Begin)
    int? _gapMs;       // the running cue's gap after it
    bool _atSpeed;     // reached AtSpeed since the cue

    Lvl L => Levels[_n.Level];

    /// <summary>The kept state (a hot reload), else a new one on the coach's level; the bests are
    /// the coach's all-time ones or better.</summary>
    Saved Standing(Saved? kept)
    {
        var n = kept ?? new Saved { Level = _d.Session?.Level ?? 0 };
        var had = _d.Session?.Bests ?? new int[0];
        n.Level = Math.Clamp(n.Level, 0, Levels.Length - 1);
        n.Bests = Enumerable.Range(0, Levels.Length)
            .Select(i => Math.Max(i < n.Bests.Length ? n.Bests[i] : 0, i < had.Length ? had[i] : 0)).ToArray();
        return n;
    }

    float Run() => L.MinS + (float)_rng.NextDouble() * (L.MaxS - L.MinS);

    /// <summary>The cue: A or D, back toward his start when he is off it (chain: the other way).</summary>
    void Cue(CCSPlayerPawn pawn, float now)
    {
        var off = Offset(pawn, _cx, _cy).Off;
        _dir = _n.Again != 0 ? _n.Again : L.Chain && MathF.Abs(off) < ChainFarU ? -_dir
            : MathF.Abs(off) < 40f ? (_rng.Next(2) == 0 ? -1 : 1) : off > 0 ? -1 : 1;
        _gapMs = _judgedAt is { } j ? (int)Math.Round((now - j) * 1000) : null;
        Go(now);
    }

    /// <summary>The run cue (again, the same way, after a missed one): STOP comes Run() after he
    /// reaches speed; not at speed by MissS, the cue is missed (Missed).</summary>
    void Go(float now)
    {
        _phase = Phase.Move;
        _d.Started ??= DrillKit.Now();  // his first cue: the clock starts now, not at the launch
        _peak = 0;
        _atSpeed = false;
        _keysSeen = false;
        _stopAt = now + MissS;
        Cued(false, now);
    }

    /// <summary>Move: his run is timed from when he first reaches speed.</summary>
    void Running(Session s, float now, float v)
    {
        if (_atSpeed || v < AtSpeed * s.Top) return;
        _atSpeed = true;
        _stopAt = now + Run();
    }

    /// <summary>A judged stop into his window at this level; up a level at >= 80 % clean of Up.</summary>
    void Track(Session s, bool clean)
    {
        var up = Math.Max(1, s.Up);
        _n.Window.Add(clean);
        if (_n.Window.Count > up) _n.Window.RemoveAt(0);
        if (_n.Level >= Levels.Length - 1 || _n.Window.Count < up || _n.Window.Count(c => c) * 5 < up * 4) return;
        _n.Level++;
        _n.Window.Clear();
        _n.Streak = 0;
        _d.Row(new Dictionary<string, object?>
        {
            ["event"] = "level", ["level"] = _n.Level, ["name"] = L.Name, ["stop"] = _n.Stops,
            ["level_best"] = _n.Bests[_n.Level],
        });
        Say(L.Chain ? "LEVEL UP: CHAIN\nNo rest: STOP, then straight the other way."  // one sentence on the HUD, the rest on his console
            : $"LEVEL UP: {L.Name.ToUpperInvariant()}\nStop within {L.StopS * 1000:0} ms.", 3f, Server.CurrentTime);
        _d.Trace($"level {_n.Level} ({L.Name}) after stop {_n.Stops}");
    }
}
