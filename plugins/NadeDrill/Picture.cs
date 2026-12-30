// NadeDrill: the lineup's picture after a counted miss (review 1797593309:
// 22 of 28 blind first throws stayed near the level start view, a median 8.5° too low, some thrown
// in 3-5 s as guesses; he never saw the lineup's view from his own seat before the marks came).
// After a counted miss (a first throw, not shown, not target_suspect; a stuck one too), once the
// pause over its landing is done, he stands on the spot frozen for PictureS, his view held on the
// exact angles, the marks drawn and the aim circle ringed white, "THIS is the picture"; then the
// next try (the marks). The next row's "pictured" is how far his view was put back on those
// angles over the picture, in degrees (0: he held still; the self-test's bot turns its head).
// A throw is never taken back or judged for how fast it was thrown (kuhy, 2026-12-20: "the flashes
// are supposed to be thrown fast, who cares how much time I took to throw them if I did them
// correctly and hit the spot"); the old ThinkS take-back (7d31048) is gone.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using System.Drawing;
using Vector3 = System.Numerics.Vector3;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill
{

    Spot? _picture;                // the lineup pictured now
    float? _pictured;              // degrees his view was put back on its exact angles, over the picture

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
        AimCross(s, Color.White, AimReach(s), 24f / Spot.AimSize);   // Ground.cs, AimWall.cs
        _d.Flash(PictureMark(s) ?? "THIS is the picture: crosshair on the yellow circle", PictureS);   // Landmark.cs
        _d.Console(s.Callout ?? s.Label);   // NadeDrill.Big.cs: one sentence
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

    string? PictureHud() => _picture is { } s ? PictureMark(s) ?? "THIS is the picture: remember it" : null;

    /// <summary>The row's "pictured" (null: no picture before this throw), then cleared.</summary>
    double? Pictured()
    {
        var p = _pictured is { } x ? Math.Round(x, 1) : (double?)null;
        _pictured = null;
        return p;
    }
}
