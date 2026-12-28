// NadeDrill: a flash that blinds him where he threw it (review 1797711069: the landing-view frames
// f02, f04, f07 and f09 are white, in chat he wrote that spot 4, "CT A Car Bottom", flashes him).
// The row's "self_blind_s" is the game's own player_blind duration for his pawn at his throw spot
// and in the view he had at the release: his camera (Cam.cs) has moved the pawn 80 u behind the
// flashbang by then, so from BackS before the burst he is held each tick at _throwPose (his spot
// and the angles his row records, taken at the release: _camFrom, 0.3 s later, had what the bot's
// view left, and 2.5 ticks were one or two moves, so FACE read 2.1 or 1.1 s and SPOT up to 3.2 s)
// for the game to measure, and the blind is cancelled the moment it is read, as the
// camera must see the landing ring (m_flFlashMaxAlpha is held at 0 while it flies, 255 after).
// The burst's EndThrow waits one frame for it, whichever of the two events comes first.
// Over SelfFlashS on the exact angles of a learn throw tags the lineup "self_flash" (coach/nadeselfflash.py).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace NadeDrill;

public sealed partial class NadeDrill
{
    const float SelfFlashS = 1.0f;   // a blind longer than this is "SELF-FLASHED"
    float? _selfBlind;               // this flashbang's blind on him, null: none read (every other nade)
    const float BackS = 0.1f;        // s before the burst: held at the throw pose every tick from then
    Pose? _throwPose;                // his pose at the release (Thrown, after DriftAt): where the blind is read

    /// <summary>The release: his spot and the angles his row records, for the burst to blind him in.</summary>
    void ThrowPose(CCSPlayerPawn pawn, Vector o) => _throwPose = new Pose(o.X, o.Y, o.Z, pawn.EyeAngles.Y, pawn.EyeAngles.X, 0, 0, 0);

    void SelfFlashLoad() => RegisterEventHandler<EventPlayerBlind>((e, _) =>
    {
        if (_phase != Phase.Flying || Current is not { Nade: "flashbang" } || !_d.IsMe(e.Userid) || !_d.IsMe(e.Attacker)) return HookResult.Continue;
        _selfBlind = Math.Max(_selfBlind ?? 0f, e.BlindDuration);
        if (_d.Me()?.PlayerPawn.Value is { } pawn) FlashAlpha(pawn, 0f);
        _d.Trace($"self blind: {e.BlindDuration:0.0}s at his throw spot");
        if (e.BlindDuration > SelfFlashS)
            _d.Me()?.PrintToChat($" {ChatColors.Red}SELF-FLASHED {e.BlindDuration:0.#} s{ChatColors.Default}: turn away after the throw");
        return HookResult.Continue;
    });

    /// <summary>Flashbang burst: the row waits a frame for his player_blind.</summary>
    void FlashEnd(float[] land)
    {
        var rep = _rep;
        Server.NextFrame(() => { if (_phase == Phase.Flying && rep == _rep) EndThrow(land, "burst"); });
    }

    /// <summary>The flashbang's last BackS: his pawn back at the throw spot and view, the blind live, to be measured.</summary>
    bool FlashBack(CCSPlayerController me, CCSPlayerPawn pawn)
    {
        if (Current is not { Nade: "flashbang" } || _proj is not { } p || _throwPose is not { } from
            || p.DetonateTime - Server.CurrentTime > BackS) return false;
        FlashAlpha(pawn, 255f);
        Game.Move(me, from);
        return true;
    }

    /// <summary>His flash's cap (0: the camera is not blinded, 255: the game's).</summary>
    static void FlashAlpha(CCSPlayerPawn pawn, float alpha)
    {
        pawn.FlashMaxAlpha = alpha;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawnBase", "m_flFlashMaxAlpha");
        if (alpha > 0f) return;
        pawn.FlashDuration = 0f;
        pawn.BlindUntilTime = Server.CurrentTime;   // not networked: a state change for it only logs a warning, each tick of a flight
        Utilities.SetStateChanged(pawn, "CCSPlayerPawnBase", "m_flFlashDuration");
    }

    /// <summary>The row's "self_blind_s": a flashbang's blind on him (0: none read), null for every other nade and a throw with no burst.</summary>
    void SelfBlind(Dictionary<string, object?> row)
    {
        var read = _selfBlind ?? (row["nade"] as string == "flashbang" && row["how"] as string == "burst" ? 0f : (float?)null);
        row["self_blind_s"] = read is { } b ? Math.Round(b, 1) : null;
    }

    /// <summary>The result, "LANDED 3", "EDGE 158", "MISSED 292": SELF-FLASHED 4.8 s in its place when the blind was long (EDGE: Edge.cs).</summary>
    string Word(bool landed, float? dist) =>
        (_selfBlind is > SelfFlashS and { } b ? $"SELF-FLASHED {b:0.#} s" : landed ? (_centred ? "LANDED" : "EDGE") : _bounced ? Fragile.Word : "MISSED")
        + (_selfBlind is > SelfFlashS ? "" : dist is { } y ? $" {y:0}" : ": no burst");   // one word and one number (NadeDrill.Big.cs)
}
