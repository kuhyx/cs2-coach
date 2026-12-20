// PeekReplay: utility first at his angle, not a dry peek, idea 1797709033586-0 (round review 1797709033586, round 18:
// he died holding an HE and a smoke at 34 HP, 4v2; "the smoke on his angle would have let you wait or fall back
// safely... the HE thrown before any peek"; rounds 9, 20 and 18 name grenades he didn't use, 4 of 17 deaths with utility).
// On idea 1797709033577-0's nade spots (Nades.cs: the grenades given at Place, a grenade out until the bot sees him, a
// win counting only after a useful throw) and idea 1797709033579-0's (NadeFight.cs: an HE or fire within 300 u of the bot).
// - A death holding a smoke makes a nade spot too (SpotNade, NadeFight.cs).
// - A smoke bursting within SmokeLineU of the line from his eye to the bot's head, thrown before the bot saw him and
//   before his first shot (its throw: _smokeGt), is a useful throw (Useful), so it can clear the spot.
// - A won nade-spot rep whose throw was not useful: the result line (Told, no new line) is
//   "WON, dry peek: SMOKE not at his angle" (it replaces "WON, no SMOKE first: not counted").
// Every row: "util_thrown" (each grenade he threw in the rep, in order: hegrenade, smokegrenade, flashbang, molotov)
// and "smoke_line_dist" (his nearest smoke burst to that line, u; null: none). Self-test: once the rep holding a
// grenade is done (NadeFight.cs), the next rep staged for nothing else throws a smoke at its start and bursts it
// halfway along the line 0.3 s in, no real smoke (it would block their sight): "test_smoke" (coach.peekangle).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Core.Attributes.Registration;
using System.Numerics;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float SmokeLineU = 150f;   // a smoke bursting this close to his line to the bot is useful
    const float SameThrowS = 0.1f;   // the same grenade seen thrown again this soon: one throw
    const float EyeZ = 64f;          // eye over the feet, without a view offset (XhairReplay/Sight.cs HeadZ)

    float? _angleRep, _smokeGt;      // the rep (its _repStart) the fields below are for; his last smoke thrown
    float _utilGt;                   // his last throw
    readonly List<string> _utilThrown = new();
    double? _smokeLine;
    bool _testSmoke, _testSmoked;    // self-test: this rep is the staged smoke rep; a staged smoke was useful

    void SyncAngle()
    {
        if (_angleRep == _repStart) return;
        SyncFight();
        _angleRep = _repStart;
        _utilThrown.Clear();
        _smokeGt = null;
        _smokeLine = null;
        _testSmoke = _d.Test && !TestAfk && !_testPush && !_testSpray && !_testSwap && !_testFollow && !_testExpose && !_testBurst && !_testMiss && !_testNade && !_testFight && _testFought && !_testSmoked;
    }

    /// <summary>Thrown: every grenade he throws, not only the first.</summary>
    void UtilThrown(string kind, float now)
    {
        SyncAngle();
        if (_utilThrown.LastOrDefault() == kind && now - _utilGt < SameThrowS) return;  // TestFlash's projectile, seen again
        _utilGt = now;
        _utilThrown.Add(kind);
        if (kind == "smokegrenade") _smokeGt = now;
    }

    /// <summary>The distance from p to the segment a-b.</summary>
    public static float ToSegment(Vector3 p, Vector3 a, Vector3 b)
    {
        var ab = b - a;
        var len = ab.LengthSquared();
        var t = len > 0f ? Math.Clamp(Vector3.Dot(p - a, ab) / len, 0f, 1f) : 0f;
        return Vector3.Distance(p, a + ab * t);
    }

    /// <summary>His eye and the bot's head now (null: either is missing).</summary>
    (Vector3 Eye, Vector3 Head)? Line()
    {
        if (_d.Me()?.PlayerPawn.Value is not { AbsOrigin: { } o } mp || _d.Bot()?.PlayerPawn.Value is not { AbsOrigin: { } b } bp) return null;
        return (new Vector3(o.X, o.Y, o.Z + (mp.ViewOffset?.Z is > 0 and var ez ? ez : EyeZ)),
                new Vector3(b.X, b.Y, b.Z + (bp.ViewOffset?.Z is > 0 and var hz ? hz : EyeZ)));
    }

    /// <summary>His smoke burst at p: its distance to his line to the bot, useful if near and before the fight.</summary>
    void Smoked(Vector3 p)
    {
        SyncAngle();
        if (!Live || _smokeGt is not { } t || Line() is not { } l) return;
        var d = Math.Round(ToSegment(p, l.Eye, l.Head), 1);
        _smokeLine = Math.Min(_smokeLine ?? double.MaxValue, d);
        if (d > SmokeLineU || _botSawGt < t || _shotGt < t) return;
        Useful(t, $"smoke {d:0} u from his line to the bot");
        _testSmoked |= _testSmoke && _usefulGt != null;
    }

    [GameEventHandler]
    public HookResult AngleSmoke(EventSmokegrenadeDetonate e, GameEventInfo info)
    {
        if (_d.IsMe(e.Userid)) Smoked(new Vector3(e.X, e.Y, e.Z));
        return HookResult.Continue;
    }

    /// <summary>Told (after PrepTold): a won nade-spot rep whose throw wasn't useful (null: NadeTold's, Told's own).</summary>
    string? DryTold(string result) => result == "won" && Current is { } s && NadeSpot(s) && _thrownGt != null && _usefulGt == null
        ? $"WON, dry peek: {NadeWord(_nadeKind ?? "")} not at his angle" : null;

    /// <summary>The row's angle fields (FightRow).</summary>
    void AngleRow(Dictionary<string, object?> row)
    {
        SyncAngle();
        row["util_thrown"] = _utilThrown.ToList();
        row["smoke_line_dist"] = _smokeLine;
        if (_d.Test) row["test_smoke"] = _testSmoke;
    }

    /// <summary>GiveNades (Place): the staged smoke rep throws at once, its burst halfway along the line 0.3 s in.</summary>
    void TestSmoke()
    {
        SyncAngle();
        if (!_testSmoke) return;
        Thrown("smokegrenade", _repStart);
        var rep = _repStart;
        AddTimer(TestThrowS, () =>
        {
            if (_repStart != rep || Line() is not { } l) return;
            _d.Trace("test smoke: halfway along his line to the bot");
            Smoked((l.Eye + l.Head) / 2f);
        });
    }
}
