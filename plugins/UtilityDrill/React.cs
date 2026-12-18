// Bots that react (review 1797520807: frozen bots looking where the enemies looked made the
// Shop-type flashes easy, 4.7 s twice; real enemies turn away). Once he threw a flash spot
// useful Tally.ReactRun times in a row (coach.utilreact: his run there over past sessions,
// then each throw of this one, F8's not), its bots start turned 0-60 degrees off their match
// look, at random, either way, and a bot that saw the flash (its eye to the projectile clear
// of the world, within ViewDeg of its look) turns away from it TurnS later: a pop flash still
// blinds them, a long lob does not. A wasted throw ends the run, and they hold still again.
// Rows add "run" (his run at the throw) and "react" (null: frozen bots): per bot its start
// offset, how long before the burst it saw the flash, whether it turned, and how far its look
// was off the burst at the burst.
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using V = CounterStrikeSharp.API.Modules.Utils.Vector;

namespace UtilityDrill;

public sealed partial class Tally
{
    public const int ReactRun = 3;   // coach.utilreact.REACT_RUN
    int[] _run;
    bool[] _flash;

    /// <summary>His useful throws at the current spot in a row, up to now (a row's "run").</summary>
    public int Run => _run[Current];

    /// <summary>The current spot's bots react: a flash spot thrown useful ReactRun times in a row.</summary>
    public bool Reacts => _flash[Current] && _run[Current] >= ReactRun;
}

public sealed partial class UtilityDrill
{
    const float StartOffDeg = 60f;  // a reacting bot starts up to this far off its match look
    const float TurnS = 0.2f;       // it turns away this long after it saw the flash
    const float ViewDeg = 60f;      // it sees what is within this of its look
    const float EyeZ = 64f, Through = 0.99f;

    static readonly TraceOptions Los = new() { InteractsWith = Contents.Solid };
    static readonly Random Rng = new();
    static bool _noTrace;   // the trace threw once: the view cone alone from then on

    bool _react;
    float[] _yaw = Array.Empty<float>(), _off = Array.Empty<float>(), _away = Array.Empty<float>();
    float?[] _saw = Array.Empty<float?>();   // server time each bot first saw the flash
    bool[] _turned = Array.Empty<bool>();

    /// <summary>A throw starts: the bots' looks, each turned at random when they react.</summary>
    void ReactStart(Spot s)
    {
        var n = s.Bots.Count;
        _react = _tally!.Reacts;
        (_yaw, _off, _away, _saw, _turned) = (new float[n], new float[n], new float[n], new float?[n], new bool[n]);
        _burstAt = float.NaN;
        for (var i = 0; i < n; i++)
        {
            _off[i] = _react ? Rng.NextSingle() * StartOffDeg * (Rng.Next(2) == 0 ? -1 : 1) : 0f;
            _yaw[i] = Off(Yaw(s.Bots[i]) + _off[i], 0f);
        }
    }

    /// <summary>Where bot i should look now: its match yaw, turned when it reacts.</summary>
    float Want(Spot s, int i) => i < _yaw.Length ? _yaw[i] : Yaw(s.Bots[i]);

    /// <summary>Each tick of the flight: a bot sees the flash, and turns from it TurnS later. The
    /// turn is placed like the start (a teleport with the new look, then Face): Face alone moved a
    /// bot's eyes only 25 of 167 degrees in 0.74 s (the util e2e of 2026-12-18).</summary>
    void Watch(Spot s)
    {
        if (!_react || _proj is not { IsValid: true } p || p.AbsOrigin is not { } at) return;
        var now = Server.CurrentTime;
        var bots = Bots();
        for (var i = 0; i < Math.Min(Math.Min(bots.Count, _yaw.Length), s.Bots.Count); i++)
        {
            if (_turned[i] || bots[i].PlayerPawn.Value is not { AbsOrigin: { } o } pawn) continue;
            var eye = new Vector3(o.X, o.Y, o.Z + EyeZ);
            var to = new Vector3(at.X, at.Y, at.Z);
            if (_saw[i] is { } t)
            {
                if (now - t < TurnS) continue;
                _turned[i] = true;
                _yaw[i] = Off(Bearing(eye, to) + 180f, 0f);
                _d.Trace($"bot {i} turns from the flash: eyes {pawn.EyeAngles.Y:0} to {_yaw[i]:0}");
                PlaceBot(bots[i], s.Bots[i], fresh: false, _yaw[i]);
            }
            else if (Sees(pawn, eye, to, _yaw[i], p)) _saw[i] = now;
        }
    }

    static float Bearing(Vector3 from, Vector3 to) => MathF.Atan2(to.Y - from.Y, to.X - from.X) * 180f / MathF.PI;

    /// <summary>Within ViewDeg of its level look at `yaw`, and no wall between.</summary>
    bool Sees(CBaseEntity pawn, Vector3 eye, Vector3 to, float yaw, CBaseEntity proj)
    {
        var d = to - eye;
        if (d.Length() < 1f) return true;
        var look = new Vector3(MathF.Cos(yaw * MathF.PI / 180f), MathF.Sin(yaw * MathF.PI / 180f), 0f);
        if (Vector3.Dot(Vector3.Normalize(d), look) < MathF.Cos(ViewDeg * MathF.PI / 180f)) return false;
        if (_noTrace) return true;
        try
        {
            var r = Trace.TraceEndShape(new V(eye.X, eye.Y, eye.Z), new V(to.X, to.Y, to.Z), pawn, Los);
            return r.Fraction >= Through || r.HitEntity() is { } e && e.Index == proj.Index;
        }
        catch (Exception e)
        {
            _noTrace = true;
            _d.Trace($"no trace ({e.Message}): a bot sees what is in its view");
            return true;
        }
    }

    /// <summary>At the burst: how far each bot's look is off it (EyesOff calls it).</summary>
    void Away(int i, CCSPlayerPawn pawn)
    {
        if (!_react || i >= _away.Length || _land is not { } l || pawn.AbsOrigin is not { } o) return;
        _away[i] = MathF.Abs(Off(pawn.EyeAngles.Y, Bearing(new Vector3(o.X, o.Y, o.Z + EyeZ), new Vector3(l[0], l[1], l[2]))));
    }

    /// <summary>The row's "react": null when the bots held still.</summary>
    object? ReactRow()
    {
        if (!_react) return null;
        var end = float.IsNaN(_burstAt) ? Server.CurrentTime : _burstAt;   // no burst: until now
        return new Dictionary<string, object?>
        {
            ["start"] = _off.Select(x => Math.Round(x)).ToArray(),
            ["saw"] = _saw.Select(t => t is { } v ? Math.Round(end - v, 2) : (double?)null).ToArray(),
            ["turned"] = _turned.ToArray(),
            ["away"] = _away.Select(x => Math.Round(x)).ToArray(),
        };
    }

    float _burstAt;   // NaN: no burst yet
}
