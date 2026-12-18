// NadeDrill: the lineup's picture after a counted miss, and no counted guess (review 1797593309:
// 22 of 28 blind first throws stayed near the level start view, a median 8.5° too low, some thrown
// in 3-5 s as guesses; he never saw the lineup's view from his own seat before the marks came).
// After a counted miss (a first throw, not shown, not target_suspect; a stuck one too), once the
// pause over its landing is done, he stands on the spot frozen for PictureS, his view held on the
// exact angles, the marks drawn and the aim circle ringed white, "THIS is the picture"; then the
// next try (the marks). The next row's "pictured" is how far his view was put back on those
// angles over the picture, in degrees (0: he held still; the self-test's bot turns its head).
// A counted throw released under ThinkS after its start (paused time not counted) is a guess: its
// grenade is taken away, "TOO FAST: think first: aim, then throw", and the throw starts again, still
// the counted one, no row; the row that counts lists their seconds, "rushed".
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using System.Drawing;
using Vector3 = System.Numerics.Vector3;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    const float PictureS = 2f;     // the picture held this long
    const float ThinkS = 4f;       // a counted throw sooner is a guess
    const float TestThinkS = 0.75f;   // self-test: its first throw (1 s on, 0.5 s of it paused) is too fast
    const float RushedS = 2f;      // the flash, then the throw again

    Spot? _picture;                // the lineup pictured now
    float? _pictured;              // degrees his view was put back on its exact angles, over the picture
    readonly List<double> _rushed = new();   // seconds of the counted throws taken back since the last row

    float Think => _d.Test ? TestThinkS : ThinkS;

    /// <summary>A throw's end: the next throw after the pause, with the picture first after a counted miss.</summary>
    void After(Spot s, bool picture)
    {
        if (!picture || _help == "fade" || s.Pos is not { Length: 3 } || s.Ang is not { Length: 2 })
        {
            Later(PauseS);
            return;
        }
        var rep = _rep;
        AddTimer(PauseS, () => { if (rep == _rep && _phase == Phase.Pause && !_pendingStart) Picture(s); }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    void Picture(Spot s)
    {
        CamOff();
        if (_d.Me() is not { PawnIsAlive: true } me)
        {
            Later(0.3f);
            return;
        }
        Game.ClearNades();   // his missed smoke must not hide the view
        Game.Place(me, s.Start(exact: true));
        Game.Freeze(me, true);
        (_picture, _pictured) = (s, 0f);
        _view = "learn";     // every mark (StartRep sets the next throw's)
        DrawMarks(s);
        if (s.AimPoint() is { } a && s.Pos is { } q)
            Marks.Text(new Vector3(a[0], a[1], a[2]), new Vector3(q[0], q[1], q[2] + s.Eye), "\u25CB", Color.White, 24f);
        _d.Flash("THIS is the picture:\ncrosshair on the yellow circle", PictureS);
        _d.Trace($"picture: {s.Label} on its exact angles for {PictureS:0} s");
        Later(PictureS);
    }

    /// <summary>Each tick of the picture: his view back on the exact angles.</summary>
    void Hold()
    {
        if (_picture is not { Ang: { Length: 2 } a } s || _d.Me() is not { } me || me.PlayerPawn.Value is not { } pawn) return;
        var d = Drift.Of(a, pawn.EyeAngles.X, pawn.EyeAngles.Y);
        if (MathF.Abs(d[0]) + MathF.Abs(d[1]) is > 0.05f and var off)
        {
            _pictured = (_pictured ?? 0f) + off;
            Game.Place(me, s.Start(exact: true));
        }
    }

    /// <summary>The picture over (CamOff: the next throw, a reload): he moves again.</summary>
    void PictureOff()
    {
        if (_picture == null) return;
        _picture = null;
        if (_d.Me() is { } me) Game.Freeze(me, false);
    }

    string? PictureHud() => _picture is { } s ? $"{s.Callout ?? s.Label}\nTHIS is the picture: remember it" : null;

    /// <summary>The row's "pictured" (null: no picture before this throw), then cleared.</summary>
    double? Pictured()
    {
        var p = _pictured is { } x ? Math.Round(x, 1) : (double?)null;
        _pictured = null;
        return p;
    }

    /// <summary>At the release: a counted throw under Think is taken back and starts again (true).</summary>
    bool Rushed(CBaseCSGrenadeProjectile proj)
    {
        var secs = Server.CurrentTime - _repStart;
        if (_tally is not { Try: 0, Retesting: false } || _shown || Current is not { TargetSuspect: false } || secs >= Think) return false;
        _rushed.Add(Math.Round(secs, 2));
        proj.Remove();
        _d.Trace($"too fast: thrown {secs:0.0}s after the start, this throw again");
        _d.Flash($"TOO FAST ({secs:0.0} s): think first: aim, then throw\nThis one again, it counts", RushedS);
        _phase = Phase.Pause;
        Later(RushedS);
        return true;
    }

    /// <summary>The row's "rushed" (null: none), then cleared.</summary>
    List<double>? RushedRow()
    {
        var r = _rushed.Count > 0 ? _rushed.ToList() : null;
        _rushed.Clear();
        return r;
    }

    /// <summary>Self-test: after a throw taken back, the bot waits out Think before it throws again.</summary>
    bool TestWait(Spot s)
    {
        if (_rushed.Count == 0 || _tally is not { Try: 0, Retesting: false } || Server.CurrentTime - _repStart >= Think) return false;
        var rep = _rep;
        AddTimer(Think, () => { if (rep == _rep) TestThrow(s); }, TimerFlags.STOP_ON_MAPCHANGE);
        return true;
    }
}
