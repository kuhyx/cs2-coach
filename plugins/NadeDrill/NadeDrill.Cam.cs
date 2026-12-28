// NadeDrill's smoke camera (kuhy 2026-12-18: "a 'smoke camera' that shows as it is being thrown
// and where it lands"). A moment after the release his view leaves his body and follows the
// grenade from behind and above (his pawn, frozen, no damage, is moved each tick, his HUD
// hidden), its flight drawn as a white line behind it (OnTick). At the burst it goes to the side over
// the landing, in the open (LandCam.cs), and looks down on it, the landing ring and the cross where it
// burst, for the pause, held there each tick (NadeDrill.CamHold.cs: frozen, it still falls); then he is put back where he threw from before the next throw is placed.
// No real camera entity: CS2 gives a live player no view but his own, so the view is his pawn.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using Vector3 = System.Numerics.Vector3;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    const float CamDelayS = 0.3f;   // he sees his own release first
    const float CamBack = 80f, CamUp = 24f;   // behind and over the grenade

    Pose? _camFrom;   // where he threw from: he goes back there
    Vector3 _camDir = Vector3.UnitX;

    /// <summary>Each flying tick: the view behind the grenade at `o`, going `v`.</summary>
    void CamFollow(Vector3 o, Vector3 v)
    {
        if (TurnTick() || Server.CurrentTime - _thrownAt < CamDelayS || _d.Me() is not { } me || me.PlayerPawn.Value is not { } pawn) return;
        if (_camFrom == null)
        {
            if (pawn.AbsOrigin is not { } p) return;
            _camFrom = new Pose(p.X, p.Y, p.Z, pawn.EyeAngles.Y, pawn.EyeAngles.X, 0, 0, 0);
            Game.Freeze(me, true);
            pawn.TakesDamage = false;
            Hide(pawn, true);
        }
        if (FlashBack(me, pawn)) return;   // SelfFlash.cs: his throw spot for the burst
        FlashAlpha(pawn, 0f);
        var flat = v with { Z = 0 };
        if (flat.Length() > 20f) _camDir = Vector3.Normalize(flat);
        Look(me, o - _camDir * CamBack + new Vector3(0, 0, CamUp), o);
    }

    /// <summary>The burst: the view on the eye CamRow chose, looking at the landing, held there (CamHold).</summary>
    void CamLand(float[] land)
    {
        if (_camFrom == null || _landEye is not { } eye || _d.Me() is not { } me) return;
        Look(me, eye.Eye, new Vector3(land[0], land[1], land[2]));
        _landFeet = eye.Eye - new Vector3(0, 0, Throw.EyeZ);
    }

    // CS2's HIDEHUD bits: weapon selection, all, health, crosshair, radar, mini scoreboard
    const uint HideAll = 1 | 1 << 2 | 1 << 3 | 1 << 8 | 1 << 12 | 1 << 13;

    /// <summary>The game's HUD off while the camera flies (kuhy: the camera "should hide my hud");
    /// the drill's own text goes too (HudBody).</summary>
    static void Hide(CCSPlayerPawn pawn, bool on)
    {
        pawn.HideHUD = on ? HideAll : 0;
        Utilities.SetStateChanged(pawn, "CBasePlayerPawn", "m_iHideHUD");
    }

    /// <summary>His eye at `eye`, looking at `at` (the pawn's origin is his feet, Throw.EyeZ under it).</summary>
    static void Look(CCSPlayerController me, Vector3 eye, Vector3 at)
    {
        var d = at - eye;
        var yaw = MathF.Atan2(d.Y, d.X) * 180f / MathF.PI;
        var pitch = -MathF.Atan2(d.Z, MathF.Sqrt(d.X * d.X + d.Y * d.Y)) * 180f / MathF.PI;
        Game.Move(me, new Pose(eye.X, eye.Y, eye.Z - Throw.EyeZ, yaw, pitch, 0, 0, 0));
    }

    /// <summary>The camera off: back where he threw from, walking, taking damage again.</summary>
    void CamOff()
    {
        PictureOff();   // Picture.cs
        _landFeet = null;
        if (_camFrom is not { } from) return;
        _camFrom = null;
        if (_d.Me() is not { } me || me.PlayerPawn.Value is not { } pawn) return;
        Game.Freeze(me, false);
        pawn.TakesDamage = true;
        Hide(pawn, false);
        FlashAlpha(pawn, 255f);
        Game.Move(me, from);
        Unslow(pawn);
    }

    /// <summary>Full speed again after the camera (kuhy: "why does my character start crawling
    /// after some of those smokes"): held in the air and moved into walls each tick, the pawn can
    /// come back slowed, ducked or out of stamina. Traced, then reset.</summary>
    void Unslow(CCSPlayerPawn pawn)
    {
        if (pawn.MovementServices is not { } ms) return;
        var m = new CCSPlayer_MovementServices(ms.Handle);
        if (pawn.VelocityModifier < 0.99f || m.Ducked || m.DuckAmount > 0.01f || m.Stamina > 0.01f)
            _d.Trace($"camera off: speed x{pawn.VelocityModifier:0.00}, ducked {m.Ducked} {m.DuckAmount:0.00}, stamina {m.Stamina:0.0}");
        pawn.VelocityModifier = 1f;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_flVelocityModifier");
        (m.Ducked, m.Ducking, m.DuckAmount, m.Stamina) = (false, false, 0f, 0f);
        Utilities.SetStateChanged(pawn, "CBasePlayerPawn", "m_pMovementServices");
    }
}
