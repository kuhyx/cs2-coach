// The utility drill without the game: session file, spot rotation, the throw formula, the score of a throw.
using System.Text.Json.Serialization;
using DrillCore;

namespace UtilityDrill;

/// <summary>One flash, HE or molotov of his matches (written by coach.utildrill), with the enemies near its burst.</summary>
public sealed class Spot
{
    [JsonPropertyName("nade")] public string Nade { get; set; } = "flashbang";   // flashbang|hegrenade|molotov
    [JsonPropertyName("weapon")] public string Weapon { get; set; } = "weapon_flashbang";
    [JsonPropertyName("label")] public string Label { get; set; } = "";
    /// <summary>Where he stood (player origin), [pitch, yaw] of his throw.</summary>
    [JsonPropertyName("pos")] public float[] Pos { get; set; } = new float[3];
    [JsonPropertyName("ang")] public float[] Ang { get; set; } = new float[2];
    [JsonPropertyName("land")] public float[] Land { get; set; } = new float[3];
    [JsonPropertyName("vel")] public float[]? Vel { get; set; }
    /// <summary>The enemies alive near the burst in the match: [x, y, z, yaw] each.</summary>
    [JsonPropertyName("bots")] public List<float[]> Bots { get; set; } = new();
    /// <summary>What his match throw did (blind seconds or damage on enemies), and on his team.</summary>
    [JsonPropertyName("match")] public float Match { get; set; }
    [JsonPropertyName("match_team")] public float MatchTeam { get; set; }
    /// <summary>A useful throw: at least this (blind seconds, damage), his own taken off.</summary>
    [JsonPropertyName("need")] public float Need { get; set; } = 2f;
    [JsonPropertyName("unit")] public string Unit { get; set; } = "s blind";
    /// <summary>What his last drill throw here did to the bots (coach.utilgap), null: never thrown.</summary>
    [JsonPropertyName("last")] public float? Last { get; set; }
    /// <summary>His useful throws here in a row up to his last (coach.utilreact): its bots react from Tally.ReactRun.</summary>
    [JsonPropertyName("run")] public int Run { get; set; }
    /// <summary>His last useful throw here (coach.utilrepeat), null: none: the one to repeat (Repeat.cs).</summary>
    [JsonPropertyName("best")] public Best? Best { get; set; }

    public bool Flash => Nade == "flashbang";
    public bool Fire => Nade is "molotov" or "incgrenade";

    /// <summary>Facing the burst, level: where he stands at the start (the throw is his).</summary>
    public Side Start => new()
    {
        Weapon = Weapon, Pos = Pos,
        Ang = new[] { 0f, MathF.Atan2(Land[1] - Pos[1], Land[0] - Pos[0]) * 180f / MathF.PI },
    };

    /// <summary>The unit, short: "s" (blind seconds) or "HP".</summary>
    public string Short => Unit == "s blind" ? "s" : Unit;

    /// <summary>The goal on the HUD ("BLIND 2 s: CT flash from Long A", UtilityDrill.Big.cs): "BLIND 2 s", "BURN 20 HP", "HURT 25 HP".</summary>
    public string Goal => (Flash ? "BLIND" : Fire ? "BURN" : "HURT") + $" {Need:0.#} {Short}";
}

public sealed class Session : DrillSession
{
    [JsonPropertyName("spots")] public List<Spot> Spots { get; set; } = new();
    [JsonPropertyName("laps")] public int Laps { get; set; } = 1;
    /// <summary>Throws at a spot; the first is the one that counts.</summary>
    [JsonPropertyName("tries")] public int Tries { get; set; } = 2;

    /// <summary>Bots the session needs at once: the most a spot has (the server has 3 free slots).</summary>
    public int BotsNeeded => Math.Min(3, Spots.Count == 0 ? 0 : Spots.Max(s => s.Bots.Count));
}

/// <summary>What one throw did: on the bots (hit) and on him (self). A flash that blinded him
/// SelfFailS or more is wasted whatever it did to them, its own fail (review 1797520807: 9.1 s
/// of self-blind on first throws; "wasted -3.4" read like a bad aim, not his own flash).</summary>
public sealed class Effect
{
    public const float SelfFailS = 0.5f;
    public float Hit { get; private set; }
    public float Self { get; private set; }

    public void Add(bool onMe, float v)
    {
        if (onMe) Self += v;
        else Hit += v;
    }

    public float Value => Hit - Self;
    public bool SelfFail(Spot s) => s.Flash && Self >= SelfFailS;
    public bool Useful(Spot s) => Value >= s.Need && !SelfFail(s);

    /// <summary>The result, one word and one number: "USEFUL 2.4 s", "WASTED 12 HP", "SELF-FLASHED 1.1 s"
    /// (the HUD's one sentence, UtilityDrill.Big.cs; the match's numbers are in the row).</summary>
    public string Line(Spot s) =>
        SelfFail(s) ? $"SELF-FLASHED {Self:0.#} s" : $"{(Useful(s) ? "USEFUL" : "WASTED")} {Hit:0.#} {s.Short}";
}

/// <summary>How he released a throw, read as the projectile appears (review 1797520807: 57% of
/// first actions moving, the nade takes 1.25 x his velocity, landings scattered 575-870 units):
/// his ground speed, in the air, crouched, his eye angles. The row's "release"; a wasted throw
/// thrown on the move says "MOVING 143 u/s" on his console (UtilityDrill.Why).</summary>
public sealed record Release(float Speed, bool Air, bool Duck, float Pitch, float Yaw, float[]? Pos = null)
{
    public const float MovingU = 10f;   // coach.nadedrill.MOVING: faster is a running throw

    public bool Moving => Speed > MovingU;

    /// <summary>"moving 143 u/s, in the air, crouched" or "still".</summary>
    public string Line => (Moving ? $"moving {Speed:0} u/s" : "still") + (Air ? ", in the air" : "") + (Duck ? ", crouched" : "");

    public Dictionary<string, object?> Row() => new()
    {
        ["speed"] = Math.Round(Speed, 1), ["air"] = Air, ["duck"] = Duck,
        ["pitch"] = Math.Round(Pitch, 1), ["yaw"] = Math.Round(Yaw, 1),
        ["pos"] = Pos?.Select(c => Math.Round(c, 1)).ToArray(),
    };
}

public static class Throw
{
    public const float Speed = 675f;   // CS:GO: 750 * 0.9 at full strength (left click)
    public const float EyeZ = 64f;     // standing eye over the origin
    public const float Gravity = 0.4f; // a thrown nade falls at 0.4 x sv_gravity

    public static string Projectile(string nade) => nade is "molotov" or "incgrenade" ? "molotov_projectile" : nade + "_projectile";

    /// <summary>CS:GO's ThrowGrenade (as NadeDrill's Model.cs): the pitch raised by up to 10
    /// degrees, 675 u/s along it plus 1.25 x his own velocity, from 16 units before the eye.</summary>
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
}

/// <summary>Throws, first throws useful; which spot and try come next. The session runs until
/// the clock (review 1797520807: 5 spots, one lap, over after 2 of 15 minutes): after the last
/// spot of a lap, a lap of the spots not cleared (useful ClearRun times in a row), those whose
/// first throw was wasted first, then the farthest behind the match (Gap.cs); all cleared, all
/// of them again. A spot behind the match comes twice a lap. Laps > 0 (a self-test) ends it.</summary>
public sealed partial class Tally
{
    public const int ClearRun = 2;
    readonly int _spots, _tries;
    int _first, _firstUseful, _at;
    float _selfFirst;
    int[] _streak, _order;
    bool[] _seen, _wasted, _cleared;
    /// <summary>The lap's order: a spot, or spot + _spots for its second visit (Gap.cs).</summary>
    public int Current => _order[_at] % _spots;
    public bool Again => _order[_at] >= _spots;
    public int Try { get; private set; }
    public int Throws { get; private set; }
    /// <summary>Spots finished (all tries thrown or skipped), over all laps.</summary>
    public int Visits { get; private set; }
    public int Lap { get; private set; } = 1;

    public Tally(int spots, int tries, IReadOnlyList<Spot>? of = null)
    {
        _spots = Math.Max(1, spots);
        _tries = Math.Max(1, tries);
        _streak = new int[_spots];
        (_seen, _wasted, _cleared) = (new bool[_spots], new bool[_spots], new bool[_spots]);
        (_match, _need, _last) = (new float[_spots], new float[_spots], new float[_spots]);
        (_run, _flash) = (new int[_spots], new bool[_spots]);
        for (var i = 0; i < _spots; i++)
            (_match[i], _need[i], _last[i], _run[i], _flash[i]) = of is { } o && i < o.Count
                ? (o[i].Match, o[i].Need, o[i].Last ?? -1f, Math.Max(0, o[i].Run), o[i].Flash) : (0f, 1f, -1f, 0, false);
        _order = Lap1();
        _best = Bests(_spots, of);
    }

    /// <summary>The next throw at the current spot is its first of the session: it counts.</summary>
    public bool Counts => !_seen[Current];
    public int Streak => _streak[Current];
    public bool Cleared => _cleared[Current];
    public int ClearedCount => _cleared.Count(c => c);

    /// <summary>The flashes' self-blind seconds on first throws (the session's end row).</summary>
    public float SelfBlindFirst => _selfFirst;

    /// <summary>A throw: useful or not, and his own blind seconds (a flash's; 0 else). `shown`
    /// (F8, on his match angles) counts nowhere: a first throw shown leaves the spot no first.</summary>
    public void Record(bool useful, float selfBlind = 0f, bool shown = false, float hit = -1f)
    {
        var i = Current;
        Throws++;
        if (!shown && hit >= 0) _last[i] = hit;
        if (shown)
            _seen[i] = true;
        else if (!_seen[i])
        {
            _seen[i] = true;
            _selfFirst += selfBlind;
            _wasted[i] = !useful;
            _first++;
            if (useful) _firstUseful++;
        }
        if (!shown) (_streak[i], _run[i]) = useful ? (_streak[i] + 1, _run[i] + 1) : (0, 0);
        if (_streak[i] >= ClearRun) _cleared[i] = true;
        if (++Try >= _tries) Skip();
    }

    public void Skip()
    {
        Try = 0;
        Visits++;
        if (Next()) return;
        Lap++;
        if (Enumerable.Range(0, _spots).All(i => _cleared[i] || _gone.Contains(i))) Array.Clear(_cleared);   // all cleared: all again
        _order = Twice(Enumerable.Range(0, _spots).Where(i => !_cleared[i] && !_gone.Contains(i)).OrderBy(i => _wasted[i] ? 0 : 1).ThenByDescending(Gap));
        _at = 0;
    }

    public bool Done(int laps) => laps > 0 && Lap > laps;

    /// <summary>Kept across a hot reload (DrillCore Keep.cs).</summary>
    public sealed record Saved(int First, int FirstUseful, int At, int Try, int Throws, int Visits, int Lap,
        int[] Order, int[] Streak, bool[] Seen, bool[] Wasted, bool[] Cleared, float SelfFirst = 0f, float[]? Last = null, int[]? Run = null, Best?[]? Best = null);
    public Saved Save() => new(_first, _firstUseful, _at, Try, Throws, Visits, Lap,
        _order.ToArray(), _streak.ToArray(), _seen.ToArray(), _wasted.ToArray(), _cleared.ToArray(), _selfFirst, _last.ToArray(), _run.ToArray(), _best.ToArray());
    public void Load(Saved k)
    {
        if (k.Order is not { Length: > 0 } o || o.Any(i => i < 0 || i >= 2 * _spots) || k.Streak?.Length != _spots
            || k.Seen?.Length != _spots || k.Wasted?.Length != _spots || k.Cleared?.Length != _spots) return;
        (_first, _firstUseful, Try, Throws, Visits, Lap) = (k.First, k.FirstUseful, Math.Clamp(k.Try, 0, _tries - 1), k.Throws, k.Visits, Math.Max(1, k.Lap));
        (_order, _at) = (o.ToArray(), Math.Clamp(k.At, 0, o.Length - 1));
        (_streak, _seen, _wasted, _cleared) = (k.Streak.ToArray(), k.Seen.ToArray(), k.Wasted.ToArray(), k.Cleared.ToArray());
        _selfFirst = Math.Max(0f, k.SelfFirst);
        if (k.Last?.Length == _spots) _last = k.Last.ToArray();
        if (k.Run?.Length == _spots) _run = k.Run.ToArray();
        if (k.Best?.Length == _spots) _best = k.Best.Select(b => b is { Ok: true } ? b : null).ToArray();
    }

    /// <summary>His console's line at a rep's start: "5/8 CT flash from Long A". The try, lap, streak and the
    /// rest are in the rows; the rep's start flash says what is new (UtilityDrill.StartRep).</summary>
    public string Line(Spot s) => $"{Current + 1}/{_spots} {s.Label}";

    /// <summary>The end screen: "first throws useful 3/5".</summary>
    public string Score => $"first throws useful {_firstUseful}/{_first}";
}
