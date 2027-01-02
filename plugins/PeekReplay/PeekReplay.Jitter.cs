// PeekReplay.Jitter.cs: the bot's timing varies once a spot has been won (review 1797597201: every rep replayed the
// same path from its start with the same engage time and reaction, and spot 2's wins came at 3.57 and 3.39 s, spot
// 7's at 2.61 and 2.71 s; he learned the replay's timing, not the peek). Once a spot has a counted win, each rep of
// it starts the killer's path up to Early s before its start or Late s after it, holds him still there 0 to MaxHold s
// before the path runs, and scales his reaction (Spot.ReactS) by FastX to SlowX. A spot lost twice in a row goes back
// to the replay's own timing until its next counted win (Model.cs Progress.Steady), so he can relearn it. Held, he
// stands still (no velocity). Each row logs "varied", "jitter_s" (the path's start, s after the recorded one),
// "hold_s" and "react_s".
using DrillCore;

namespace PeekReplay;

/// <summary>One rep's timing of the killer. No CounterStrikeSharp types: plain C#.</summary>
public readonly record struct Timing(bool Varied, float JitterS, float HoldS, float ReactS)
{
    public const float Early = 0.5f, Late = 0.8f, MaxHold = 1f, FastX = 0.7f, SlowX = 1.2f;
    public const float MinWalkS = 0.3f;  // a late start still walks this long before his shot's engage

    /// <summary>The replay's own timing, or (varied) a random one. `engageAt`: the path time he engages at
    /// on his own (EngageT less the bot's aim lead); a late start never goes past MinWalkS before it.</summary>
    public static Timing Of(Spot s, bool varied, Random rng, float engageAt)
    {
        if (!varied) return new(false, 0f, 0f, s.ReactS);
        float U(float lo, float hi) => lo + (float)rng.NextDouble() * (hi - lo);
        var late = Math.Max(0f, Math.Min(Late, engageAt - MinWalkS - s.Start));
        return new(true, U(-Early, late), U(0f, MaxHold), s.ReactS * U(FastX, SlowX));
    }

    /// <summary>The killer's path time `since` s into the rep: held at its start for HoldS, then it runs.</summary>
    public float PathT(Spot s, float since) => s.Start + JitterS + Math.Max(0f, since - HoldS);

    /// <summary>The killer's pose `since` s into the rep; still (no velocity) while held.</summary>
    public Pose At(Spot s, float since)
    {
        var q = Path16.At(s.Frames, PathT(s, since));
        return since < HoldS ? q with { Vx = 0, Vy = 0, Vz = 0 } : q;
    }

    /// <summary>How long a rep may run: the hold, his path from its start to the recorded death, and `extra`.</summary>
    public float Cap(Spot s, float extra) => HoldS + s.End - s.Start - JitterS + extra;
}

public sealed partial class PeekReplay
{
    static readonly Random JitterRng = new();
    Timing _timing;

    /// <summary>At the rep's start (Place): this rep's timing of the killer.</summary>
    void Vary(Spot s) => _timing = Timing.Of(s, _progress?.Varied == true && _d.On("timing"), JitterRng, s.EngageT - BotLeadS);

    float PathT(Spot s, float now) => _timing.PathT(s, _testStuck ? 0f : RepSince(now));  // less a stop check's hold (StopCheck.cs)
    Pose KillerAt(Spot s, float now) => _timing.At(s, _testStuck ? 0f : RepSince(now));

    Dictionary<string, object?> TimingRow() => new()
    {
        ["varied"] = _timing.Varied, ["jitter_s"] = Math.Round(_timing.JitterS, 2),
        ["hold_s"] = Math.Round(_timing.HoldS, 2), ["react_s"] = Math.Round(_timing.ReactS, 3),
        ["slow_s"] = SlowS(),  // PeekReplay.Slow.cs
    };
}
