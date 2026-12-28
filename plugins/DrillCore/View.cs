// A player's view, set without tilting his body (review 1798457114: 22 of 25 exact-angles nade throws
// left 0.9 to 7.7 degrees too low, the more the steeper the lineup). Teleport(pos, angles, vel) does two
// things with its angles: it queues a view change for his client (m_ServerViewAngleChanges) and turns his
// BODY by them, pitch and all. The body keeps that pitch until the next teleport, and the eye, 64 u up,
// turns with it: on a 52 degree lineup it stood 50 u behind his feet and 40 u up. From there the aim
// cross (drawn from the upright eye) looked too low, he put his crosshair on it, and the nade left from
// the wrong place too. So the body gets the yaw alone, and the pitch goes into the view change that
// Teleport just queued (same tick, before anything is sent: his client reads one change with both).
// If the queue is not as expected (a game update), the old way is used: the view right, the body tilted.
// A bot has no client to tell: the game queues nothing for it (seen on the server, 2026-12-28), its eye is
// written here and its body stands upright. The self-test sets BotAsClient: the fake-client flag is off for
// the call alone, so the game queues the bot's change by the same code as his, and the pitch goes into it.
// Body() and Queued() read both back (NadeDrill Placed.cs logs them on every throw's row).
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Memory;

namespace DrillCore;

public static class View
{
    const string Change = "ViewAngleServerChange_t";
    const float Same = 0.05f;   // degrees: the queued change is the one just asked for
    const uint Fake = 1u << 8;  // FL_FAKECLIENT, on a bot's controller

    /// <summary>Self-test: a bot gets the view change his client would get (see the file).</summary>
    public static bool BotAsClient;

    /// <summary>a - b in degrees, in -180..180.</summary>
    public static float Off(float a, float b) => ((a - b) % 360f + 540f) % 360f - 180f;

    /// <summary>His view on pitch and yaw, his body upright on the yaw; `pos`, `vel`: as Teleport's (null: kept).
    /// `tilt`: the old way, the body on the pitch too. False: the body is tilted.</summary>
    public static bool Set(CCSPlayerPawn pawn, float pitch, float yaw, Vector3? pos = null, Vector3? vel = null, bool tilt = false)
    {
        var upright = false;
        var bot = pawn.Controller.Value is { } who && (who.Flags & Fake) != 0 ? who : null;
        if (!tilt)
        {
            Turn(pawn, bot, pos, new Vector3(0, yaw, 0), vel);
            if (Newest(pawn) is { } c && (int)c.NType == 1   // 1: an absolute angle
                && MathF.Abs(Off(c.QAngle.Y, yaw)) < Same && MathF.Abs(c.QAngle.X) < Same)
            {
                c.QAngle.X = pitch;
                Utilities.SetStateChanged(pawn, "CBasePlayerPawn", "m_ServerViewAngleChanges");
                upright = true;
            }
            else upright = bot != null && !BotAsClient;   // no client: its eye is written below
        }
        if (!upright) Turn(pawn, bot, pos, new Vector3(pitch, yaw, 0), vel);
        pawn.EyeAngles.X = pitch;
        pawn.EyeAngles.Y = yaw;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_angEyeAngles");
        return upright || MathF.Abs(pitch) < Same;
    }

    /// <summary>Teleport; under BotAsClient a bot (`bot`: its controller) counts as a real client for it.</summary>
    static void Turn(CCSPlayerPawn pawn, CBasePlayerController? bot, Vector3? pos, Vector3 to, Vector3? vel)
    {
        var lift = bot != null && BotAsClient;
        if (lift) bot!.Flags &= ~Fake;
        try { pawn.Teleport(pos, to, vel); }
        finally { if (lift) bot!.Flags |= Fake; }
    }

    /// <summary>The body's pitch: 0 when he stands upright.</summary>
    public static float? Body(CCSPlayerPawn pawn) => pawn.AbsRotation is { } r ? Off(r.X, 0) : null;

    /// <summary>The [pitch, yaw] his client was last told to look at; null with nothing queued.</summary>
    public static float[]? Queued(CCSPlayerPawn pawn) => Newest(pawn) is { } c ? new[] { c.QAngle.X, c.QAngle.Y } : null;

    /// <summary>The newest queued view change. CounterStrikeSharp's vector indexes handles only, so it is
    /// read by the element's size from the first one.</summary>
    static ViewAngleServerChange_t? Newest(CCSPlayerPawn pawn)
    {
        var v = pawn.ServerViewAngleChanges;
        var (n, size) = (v.Count, Schema.GetClassSize(Change));
        if (n <= 0 || size <= 0) return null;
        var first = NativeAPI.GetNetworkVectorElementAt(v.Handle, 0);
        return first == 0 ? null : new ViewAngleServerChange_t(first + (n - 1) * size);
    }
}
