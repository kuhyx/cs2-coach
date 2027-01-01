// How he stopped for his first shot of a rep, idea 1797606066-5 (review 1797606066: 0 % counter-strafes and
// 40 % of his first shots moving in the demo; at t 156.91 he fired the AK holding A and died with 2 hits, and
// no rep row had his speed or stop, so the drill could not tie the stop to the result). The peeks drill's
// judge, PeekReplay/FirstStop.cs (linked, one rule for both drills), samples every Wait and Live tick and
// takes his first shot after the cue. The row logs "speed", "limit" (his gun's accurate speed, coach.tradedrill
// session), "moving" (over it), "stop" (counter, release, still or moving) and "stop_ms". A kill opened by a
// shot on the move (FirstStop.Moving: moving, or released under 80 ms after the stop, as peeks' won_moving) is
// "traded_moving": no trade (traded false, a non-trade for the ladder, tries and hints), so it never counts
// toward WinsNeeded; flashed "TRADED, moving shot (142 u/s): not counted. Stop first".
// Self-test: until a rep ends traded_moving, the bot playing him is pushed sideways (TestPushV) from the
// moment the bots fight to its first shot; on the other reps it is held still then (bots strafe as they
// shoot, so every trade of the bot would be on the move and no spot would ever clear). Not on the knife rep.
// A bot held still loses the killer's first burst (two e2e runs: 40 reps lost in a row, no shot), so a held
// rep gives it TestHeldHp once, as peeks' TestSprayHp: it lives to shoot back. A pushed rep too: at 1 HP its
// moving first shot missed in 2 of 10 runs, the killer (on him since mutual sight) one-tapped it, and every
// rep stayed pushed (no traded_moving), so the scripted follow and held reps slid into lap 2 and a spot never
// traded at full speed before lap 3 (the stage check failed). A push into a wall stopped him and his first
// shot was a "release" at 2-16 u/s, not a moving one (two e2e runs, 2027-01-01): a blocked push turns round.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;
using PeekReplay;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float DefaultLimit = 78.2f;  // 230 u/s * 0.34: a gun coach.analyze does not list
    const float TestPushV = 250f;      // self-test: the pushed rep's sideways speed
    const string TradedMoving = "traded_moving";
    const int TestHeldHp = 500;        // self-test: the held bot's health for the fight

    readonly FirstStop _first = new();
    bool _fight, _testMoved, _testHp;           // the bots fight (bot_stop 0); self-test: a rep ended traded_moving
    float _testSide = 1f;                       // self-test: which way he is pushed

    static float Limit(Spot s) => s.Limit > 0 ? s.Limit : DefaultLimit;

    void ResetStop()
    {
        _first.Reset();
        (_fight, _testHp) = (false, false);
        ResetCue();  // TradeDrill.Cue.cs
    }

    /// <summary>Wait and Live, each tick: his velocity, view and keys (FirstStop.Sample).</summary>
    void SampleStop(Spot s, float now)
    {
        TestAim(s);  // TradeDrill.TestAim.cs: the self-test's bot looks at the killer
        if (_d.Me() is not { } me) return;
        if (_d.Test && _fight && _first.Speed == null) TestMove(me);
        if (me.PlayerPawn.Value is not { AbsVelocity: { } v } pawn) return;
        var keys = me.Pawn.Value?.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] : 0;
        _first.Sample(v.X, v.Y, pawn.EyeAngles.Y, keys, Limit(s), now);
    }

    /// <summary>His first shot after the cue: his speed and how he stopped.</summary>
    void FirstShot(CCSPlayerController? me, Spot? s)
    {
        if (me == null || s == null) return;
        if (!_first.Fire(Game.Speed(me), Limit(s), Server.CurrentTime)) return;
        _shotOff = OffDeg(me, Killer());  // TradeDrill.Cue.cs
        _d.Trace($"first shot at {_first.Speed:0} u/s (limit {Limit(s)}): {_first.Class}, stop {_first.StopS * 1000:0} ms, {_shotOff}° off");
    }

    /// <summary>A trade opened on the move is none: traded_moving.</summary>
    string Moved(string result)
    {
        if (result != "traded" || !_first.Moving) return result;
        _testMoved = _d.Test;
        return TradedMoving;
    }

    /// <summary>The row's stop fields, and the cue's.</summary>
    Dictionary<string, object?> StopRow(Spot s)
    {
        var row = _first.Row();
        row["limit"] = Limit(s);
        return row.Concat(CueRow()).ToDictionary(kv => kv.Key, kv => kv.Value);  // TradeDrill.Cue.cs
    }

    /// <summary>The flash's first line for a trade on the move.</summary>
    string MovingText() => $"TRADED, but moving\n({_first.Why()}): not counted. Stop first";

    /// <summary>The flash's line on his first shot's speed and stop.</summary>
    string StopText() => _first.Speed is not { } v ? "" : $"\nfirst shot at {v:0} u/s: " + _first.Class switch
    {
        "moving" => "MOVING", "counter" => "counter-strafed", "release" => "released (sliding stop)", _ => "standing still",
    };

    /// <summary>Self-test: the bot playing him pushed sideways until a rep ends traded_moving, else held still.</summary>
    void TestMove(CCSPlayerController me)
    {
        if (!_testHp && !_knifed && me.PlayerPawn.Value is { } held)
        {
            _testHp = true;
            held.Health = TestHeldHp;
            Utilities.SetStateChanged(held, "CBaseEntity", "m_iHealth");
        }
        if (_testMoved || _knifed || me.PlayerPawn.Value is not { } pawn)
        {
            Game.Push(me, 0, 0);
            return;
        }
        NoTestKnife(pawn);
        if (pawn.AbsVelocity is { } v && MathF.Sqrt(v.X * v.X + v.Y * v.Y) < TestPushV / 2) _testSide = -_testSide;
        var r = (pawn.EyeAngles.Y + 90f * _testSide) * MathF.PI / 180f;
        Game.Push(me, TestPushV * MathF.Cos(r), TestPushV * MathF.Sin(r));
    }

    /// <summary>Self-test, a pushed rep: a running bot pulls its knife (e2e 2026-12-18, rep 1 knifed in Live)
    /// and takes no `use`, so its knife is taken; the knife rep keeps it (_knifed).</summary>
    static void NoTestKnife(CCSPlayerPawn pawn)
    {
        if (pawn.WeaponServices is not { } ws) return;
        foreach (var w in ws.MyWeapons.Select(h => h.Value).Where(w => w is { IsValid: true } && IsKnife(w.DesignerName)).ToList())
        {
            pawn.RemovePlayerItem(w!);
            w!.Remove();
        }
    }
}
