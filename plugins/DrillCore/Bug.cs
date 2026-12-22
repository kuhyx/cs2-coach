// A problem he reports in chat is logged with his pawn at that tick (idea 1797770120-1, review 1797770120: "I just
// cannot jump", "its like i ma stuck in this place" at T A Site, and the replies explained it away; nothing kept
// what his pawn was doing, so neither the review nor the fix could see it).
//
// A chat line that names a problem (Names: the same pattern as coach.chatbug.BUG) gets a row {"event": "bug",
// "text", "hud", "pawn", "at"} in results.jsonl: pawn = his move type, actual move type, on ground (FL_ONGROUND),
// a ground entity, frozen, vz and duck amount right then; at = the drill's spot and try from its kept State
// (Current and Try, 1-based), when it has them. The same "pawn" and "at" go into the chat_in line, so
// coach.drillchat logs them with its fixed reply. HUD: nothing new (the reply is the chat answer he already gets).
using System.Text.Json;
using System.Text.RegularExpressions;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    public const string Names = @"(?i)\b(can[’']?t|cannot|can not|stuck|broken|bug\w*|(do(es)?n[’']?t|do(es)?\snot|not) work(ing|s)?|fix (it|this|that|the))\b";

    public static bool IsBug(string text) => Regex.IsMatch(text, Names);

    /// <summary>When `text` names a problem: his pawn and the drill's spot and try into chat line `line`, and the
    /// bug row in results.jsonl.</summary>
    void Bugged(CCSPlayerController p, string text, string hud, Dictionary<string, object?> line)
    {
        if (!IsBug(text)) return;
        (line["pawn"], line["at"]) = (PawnNow(p), At());
        Row(new Dictionary<string, object?> { ["event"] = "bug", ["text"] = text, ["hud"] = hud, ["pawn"] = line["pawn"], ["at"] = line["at"] });
        Trace($"bug reported: {text} · {JsonSerializer.Serialize(line["pawn"])}");
    }

    /// <summary>What his pawn is doing this tick (null: no pawn).</summary>
    public static Dictionary<string, object?>? PawnNow(CCSPlayerController p)
    {
        if (p.PlayerPawn.Value is not { IsValid: true } pawn) return null;
        static string N(MoveType_t m) => m.ToString().Replace("MOVETYPE_", "");
        var flags = (PlayerFlags)pawn.Flags;
        float? duck = pawn.MovementServices is { } ms ? new CCSPlayer_MovementServices(ms.Handle).DuckAmount : null;
        return new Dictionary<string, object?>
        {
            ["move_type"] = N(pawn.MoveType), ["actual_move_type"] = N(pawn.ActualMoveType),
            ["on_ground"] = flags.HasFlag(PlayerFlags.FL_ONGROUND), ["ground_entity"] = pawn.GroundEntity.IsValid,
            ["frozen"] = flags.HasFlag(PlayerFlags.FL_FROZEN), ["vz"] = Math.Round(pawn.AbsVelocity.Z, 1),
            ["duck_amount"] = duck is { } d ? Math.Round(d, 2) : null,
            ["pos"] = pawn.AbsOrigin is { } o ? new[] { Math.Round(o.X, 1), Math.Round(o.Y, 1), Math.Round(o.Z, 1) } : null,
        };
    }

    /// <summary>{"spot", "try"} (1-based) from the drill's kept State's Current and Try, or null.</summary>
    Dictionary<string, object?>? At()
    {
        try
        {
            if (State() is not { } st) return null;
            var e = JsonSerializer.SerializeToElement(st);
            if (e.ValueKind != JsonValueKind.Object) return null;
            int? N(string k) => e.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.Number ? v.GetInt32() + 1 : null;
            return new Dictionary<string, object?> { ["spot"] = N("Current"), ["try"] = N("Try") };
        }
        catch (Exception ex) when (ex is JsonException or NotSupportedException or InvalidOperationException or FormatException)
        {
            return null;
        }
    }
}
