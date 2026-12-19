// The nade drill without the game: session file, spot rotation, the throw formula, HUD text.
using System.Text.Json.Serialization;
using DrillCore;

namespace NadeDrill;

/// <summary>One lineup (written by coach.nadedrill): where he threw from, how he aimed, where it burst.</summary>
public sealed partial class Spot
{
    [JsonPropertyName("nade")] public string Nade { get; set; } = "smokegrenade";   // smokegrenade|molotov|flashbang|hegrenade
    [JsonPropertyName("weapon")] public string Weapon { get; set; } = "weapon_smokegrenade";
    [JsonPropertyName("side")] public string? SideName { get; set; }
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    /// <summary>Where he stood (player origin); null: a practice lineup, he walks there from spawn.</summary>
    [JsonPropertyName("pos")] public float[]? Pos { get; set; }
    /// <summary>[pitch, yaw] of his throw: shown only on F8 (css_nade_show).</summary>
    [JsonPropertyName("ang")] public float[]? Ang { get; set; }
    [JsonPropertyName("land")] public float[] Land { get; set; } = new float[3];
    [JsonPropertyName("radius")] public float Radius { get; set; } = 90f;
    /// <summary>His own velocity at the throw (a running or jump throw): the self-test throws with it.</summary>
    [JsonPropertyName("vel")] public float[]? Vel { get; set; }
    [JsonPropertyName("air")] public float? Air { get; set; }

    /// <summary>Facing the target, level: where he stands at the start of a throw (the aim is his).</summary>
    public float[] Facing => Pos is { Length: 3 } p
        ? new[] { 0f, MathF.Atan2(Land[1] - p[1], Land[0] - p[0]) * 180f / MathF.PI }
        : new[] { 0f, 0f };

    /// <summary>coach.nadedrill.stage: "learn" (the marks, the exact angles), "aim" (on the spot,
    /// facing the target, the aim his own), "call" (only the call: he walks there from spawn).</summary>
    [JsonPropertyName("stage")] public string Stage { get; set; } = "aim";
    /// <summary>What a teammate would call: "Smoke: Window".</summary>
    [JsonPropertyName("callout")] public string? Callout { get; set; }
    /// <summary>cs2util's own steps, when it has them ("Hold W and run forward, then ...").</summary>
    [JsonPropertyName("instruction")] public string? Instruction { get; set; }
    /// <summary>cs2util's movement: "standing", "crouching", "W", "running_one_step", ...</summary>
    [JsonPropertyName("move")] public string Move { get; set; } = "standing";

    /// <summary>Where the crosshair goes: a point `d` units along the lineup's angles from the eye.</summary>
    public float[]? AimPoint(float d = 200f)
    {
        if (Pos is not { Length: 3 } p || Ang is not { Length: 2 } a) return null;
        float pr = a[0] * MathF.PI / 180f, yr = a[1] * MathF.PI / 180f;
        return new[] { p[0] + d * MathF.Cos(pr) * MathF.Cos(yr), p[1] + d * MathF.Cos(pr) * MathF.Sin(yr), p[2] + Eye - d * MathF.Sin(pr) };
    }

    /// <summary>His eye over the spot: a crouched lineup's is lower.</summary>
    public float Eye => Move == "crouching" ? 46f : Throw.EyeZ;

    /// <summary>A moving lineup's run on the ground, from its spot (cs2util's setpos is where it
    /// starts: "stand at ..., take one step forward and throw") to about where he lets go; null
    /// for a standing one. Lengths: CS2's run (250 u/s) and walk, a step about 0.15 s.</summary>
    public float[]? RunEnd()
    {
        if (Pos is not { Length: 3 } p || Ang is not { Length: 2 } a) return null;
        var (len, turn) = Move switch
        {
            "running_one_step" => (40f, 0f), "running_two_steps" => (80f, 0f), "walking_one_step" => (20f, 0f),
            "walking_two_steps" => (40f, 0f), "W" => (100f, 0f), "running" => (150f, 0f),
            "running_left" => (100f, 90f), "running_right" => (100f, -90f), _ => (0f, 0f),
        };
        if (len == 0f) return null;
        var y = (a[1] + turn) * MathF.PI / 180f;
        return new[] { p[0] + len * MathF.Cos(y), p[1] + len * MathF.Sin(y), p[2] };
    }

    /// <summary>Why a throw from the lineup's spot went wrong: his place, angles, jump and button at the
    /// release against the lineup's (Nade Arena tells the same; Release.cs); "" when none stands out.</summary>
    public string Why(float[] at, float pitch, float yaw, float vz, float? jumpMs = null, string? click = null)
    {
        if (Pos is not { Length: 3 } p || Ang is not { Length: 2 } a) return "";
        var out_ = new List<string>();
        var off = MathF.Sqrt((at[0] - p[0]) * (at[0] - p[0]) + (at[1] - p[1]) * (at[1] - p[1]));
        // a moving throw leaves the ring before the release: only a standing one is judged on it
        if (off > 8f && Move is ("standing" or "crouching")) out_.Add($"spot {off:0} off");
        var dp = pitch - a[0];
        var dy = ((yaw - a[1]) % 360f + 540f) % 360f - 180f;
        // the fix, not his aim (reviews 1797593309, 1797596074: "44.3° up" read as where he aimed): "aim 44° HIGHER, 10° more RIGHT"
        var aim = new List<string>();
        if (MathF.Abs(dp) > 0.5f) aim.Add($"{MathF.Abs(dp):0}° {(dp > 0 ? "HIGHER" : "LOWER")}");
        if (MathF.Abs(dy) > 0.5f) aim.Add($"{MathF.Abs(dy):0}° more {(dy > 0 ? "RIGHT" : "LEFT")}");
        if (aim.Count > 0) out_.Add("aim " + string.Join(", ", aim));
        out_.AddRange(Release.Parts(this, vz, jumpMs, click));
        return string.Join(", ", out_);
    }

    public Side Start(bool exact) => new() { Weapon = Weapon, Pos = Pos, Ang = exact && Ang is { Length: 2 } ? Ang : Facing };

    /// <summary>The HUD's word for this throw's view (the marks show the rest).</summary>
    public string Hint(string view, bool flying) => flying ? "in the air" : view switch
    {
        "learn" => "EXACT ANGLES",
        "hints" => "MARKS",
        "fade" => "MARKS FOR 3 S",
        "nudge" => "AIM FOR 1 S",
        "call" => "CALL: go there",
        _ => Pos == null ? "walk there" : "BLIND",
    };
}

public sealed partial class Session : DrillSession
{
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
    [JsonPropertyName("laps")] public int Laps { get; set; } = 1;
    /// <summary>Most throws at a spot, a ceiling only: a spot moves on once passed or after
    /// Tally.MissesToSkip misses in a row at one level (review 1797593309: with 3 no spot that
    /// missed its blind throw could pass, that takes 1 + 3 x Tally.InARow); the first counts.</summary>
    [JsonPropertyName("tries")] public int Tries { get; set; } = 20;
    /// <summary>A walkthrough: every throw starts on the exact angles (nothing counts).</summary>
    [JsonPropertyName("show_angles")] public bool ShowAngles { get; set; }
    /// <summary>No throw this long is stuck (a miss: the next try gets more help); null: StuckS
    /// on the spot, StuckCallS from spawn. The self-test sets a short one.</summary>
    [JsonPropertyName("stuck_s")] public float? StuckS { get; set; }
    /// <summary>A self-test's staged rows (a results.jsonl): Taught.Check runs on its session too,
    /// with them (a real session's: its own results.jsonl).</summary>
    [JsonPropertyName("taught_from")] public string? TaughtFrom { get; set; }
    /// <summary>The crashed session this one goes on from (coach.naderesume; Resume.cs).</summary>
    [JsonPropertyName("resume_of")] public string? ResumeOf { get; set; }
    public const float StuckSpotS = 30f, StuckCallS = 45f;
    public float Stuck(string view) => StuckS ?? (view == "call" ? StuckCallS : StuckSpotS);
}

public static class Throw
{
    public const float Speed = 675f;   // CS:GO: 750 * 0.9 at full strength (left click)
    public const float EyeZ = 64f;     // standing eye over the origin
    public const float Gravity = 0.4f; // CS:GO's GRENADE_GRAVITY: a thrown nade falls at 0.4 x sv_gravity

    public static string Projectile(string nade) => nade switch
    {
        "molotov" or "incgrenade" => "molotov_projectile",
        _ => nade + "_projectile",     // smokegrenade, flashbang, hegrenade, decoy
    };

    /// <summary>CS:GO's ThrowGrenade: the pitch raised by up to 10 degrees, 675 u/s along it,
    /// plus 1.25 x his own velocity; from the eye, 16 units forward (the 22-unit hull trace
    /// minus its 6-unit backup, with no wall in the way).</summary>
    public static (float[] src, float[] vel) From(float[] pos, float pitch, float yaw, float[]? own)
    {
        if (pitch > 90f) pitch -= 360f;
        else if (pitch < -90f) pitch += 360f;
        pitch -= (90f - MathF.Abs(pitch)) * 10f / 90f;
        var p = pitch * MathF.PI / 180f;
        var y = yaw * MathF.PI / 180f;
        var f = new[] { MathF.Cos(p) * MathF.Cos(y), MathF.Cos(p) * MathF.Sin(y), -MathF.Sin(p) };
        var v = own is { Length: 3 } o ? o : new float[3];
        var src = new float[3];
        var vel = new float[3];
        for (var i = 0; i < 3; i++)
        {
            src[i] = pos[i] + (i == 2 ? EyeZ : 0f) + f[i] * 16f;
            vel[i] = f[i] * Speed + v[i] * 1.25f;
        }
        return (src, vel);
    }

    public static float Dist(float[] a, float[] b) =>
        MathF.Sqrt((a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1]) + (a[2] - b[2]) * (a[2] - b[2]));
}

/// <summary>Throws, first throws landed; which spot and try come next.</summary>
public sealed partial class Tally
{
    readonly int _tries;
    int _spots;   // grows by the spares (Spare.cs)
    public int Spots => _spots;
    int _first, _firstLanded, _tests;
    public int Current { get; private set; }
    public int Try { get; private set; }
    /// <summary>Where he is with this spot (kuhy: "firstly I throw blind, if I hit it blind then
    /// make me throw it again and if I do 2 correct blind throws in a row let me pass ... if I do
    /// NOT make me do it with the target and place where should I stand ... take out the place
    /// where I stand ... make the aim hide after ... 3 seconds, if I again do it correctly twice
    /// then test me twice completely blind and if I pass THEN lets move"): blind (2 landed in a
    /// row: passed) -> a miss: hints (the marks; 2 in a row) -> fade (no pillar, the aim gone
    /// after 3 s; 2 in a row) -> test (blind; 2 in a row: passed). A miss past blind: hints.</summary>
    public string Level { get; private set; } = "blind";
    public int Streak { get; private set; }
    /// <summary>Misses on this visit.</summary>
    public int Misses { get; private set; }
    public int Throws { get; private set; }
    /// <summary>Misses in a row at this level (a miss moving the level starts it again).</summary>
    public int MissRun { get; private set; }
    /// <summary>Spots finished (all tries thrown or skipped), over all laps.</summary>
    public int Visits { get; private set; }

    public Tally(int spots, int tries)
    {
        _spots = Math.Max(1, spots);
        _tries = Math.Max(1, tries);
    }

    public const int InARow = 2;
    /// <summary>Misses in a row at one level that move the spot on, unpassed.</summary>
    public const int MissesToSkip = 3;

    /// <summary>A throw: `shown` (on the exact angles) moves no level. True when the spot is passed.
    /// The spot moves on once passed, after MissesToSkip misses in a row at one level, or at the
    /// session's tries (a ceiling).</summary>
    public bool Record(bool counts, bool landed, bool shown = false, bool test = false, float now = 0f)
    {
        (Throws, RowWhy) = (Throws + 1, null);
        if (VoidThrow()) return false;   // LearnVoid.cs
        if (Retesting)
        {
            RetestThrow(landed, shown);   // Retest.cs, Comeback.cs
            return false;
        }
        if (counts)
        {
            _first++;
            if (landed) _firstLanded++;
            if (test) _tests++;
        }
        if (!landed) Misses++;
        var passed = false;
        var stuck = false;
        if (!shown)
        {
            var was = Level;
            Streak = landed ? Streak + 1 : 0;
            MissRun = landed ? 0 : MissRun + 1;
            stuck = MissRun >= MissesToSkip;
            if (!landed) Level = "hints";
            else if (Streak >= InARow)
            {
                passed = Level is "blind" or "test";
                if (Level == "hints") QueueRetest(Current, now);   // landed twice with help: Retest.cs
                (Level, Streak) = (Level == "hints" ? "fade" : "test", 0);
            }
            if (Level != was) (MissRun, Brief) = (0, false);
        }
        else if (Level == "learn") Level = "hints";   // a big miss's exact try (Help.cs), then the marks
        if (stuck && !passed) QueueComeback(Current, now);   // left on misses: Comeback.cs
        if (passed || stuck || ++Try >= _tries) Skip();
        return passed;
    }

    public void Skip()
    {
        if (Retesting)
        {
            RetestDone(false, true);   // skipped: back where the session was, not counted
            return;
        }
        Try = 0;
        Misses = MissRun = 0;
        (Level, Streak) = ("blind", 0);
        Visits++;
        Current = (Current + 1) % _spots;
    }

    public bool Done(int laps) => Ended(laps) && _due.Count == 0 && !Retesting;

    /// <summary>This throw's view: blind and test are blind (a call-stage lineup's blind is the
    /// call, from spawn; a learn-stage one's first try is on the exact angles, not counted),
    /// hints and fade as they say.</summary>
    public string View(Spot s) => Level switch
    {
        "blind" => s.Stage switch { "call" => "call", "learn" when Try == 0 => "learn", _ => "blind" },
        "test" or "retest" => "blind", "fade" when Brief => "nudge", _ => Level,
    };

    /// <summary>What comes next, for the result's flash.</summary>
    public string Next() => Level switch
    {
        "blind" or "test" => Streak > 0 ? $"Again blind ({Streak}/{InARow})" : (Try == 0 ? "" : "Blind"),
        "hints" => Streak > 0 ? $"Again with marks ({Streak}/{InARow})" : "Next: with the marks",
        "learn" => "Next: on the exact angles",
        "retest" => "Next: RETEST blind",
        "fade" when Brief => Streak > 0 ? $"Again, the aim 1 s ({Streak}/{InARow})" : "Next: the aim for 1 s",
        _ => Streak > 0 ? $"Again, marks 3 s ({Streak}/{InARow})" : "Next: marks for 3 s",
    };

    public string Line(Spot s) => $"{Current + 1}/{_spots} {s.Label}";

    /// <summary>First throws that test his memory (counted, of a lineup past "learn") the gate needs
    /// (coach.nadescore LAST; review 1797596074: a 5-minute session served 3, so "0/3" read like a
    /// score on a 5/5 gate it could not reach).</summary>
    public const int GateTests = 5;

    /// <summary>The score, "first throws 3/5 needed" until the session has GateTests tests.</summary>
    public string Score => _tests < GateTests ? $"first throws {_tests}/{GateTests} needed" : $"{_firstLanded}/{_first}";

    public string Footer(double secondsLeft) => $"{Score} · {DrillKit.Clock(secondsLeft)}";
}
