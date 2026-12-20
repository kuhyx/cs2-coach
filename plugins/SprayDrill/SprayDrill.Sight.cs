// SprayDrill's line of sight to the bot (Sight.cs, session review idea 1797521996-0): checked at
// each spot's start, once he and the bot stand there. A door in the way goes; a wall or box moves
// his spot sideways; a spot with no sight at all is skipped (an "event": "blocked" row), unless
// every spot of the session is so (then he plays it as before, free to step out). A spray whose
// bullets mostly stopped short of the chest on the line to it is "blocked", not a 0-hit spray.
// Each spray row: "sight" (clear|door|nudged|blocked|untraced), "nudge" (u) and "short" (bullets).
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace SprayDrill;

public sealed partial class SprayDrill
{
    const int MaxDoors = 4;  // doors removed for one spot before it counts as blocked
    string _sight = "untraced";
    float _nudge;
    int _doors;
    Vector3? _at;  // his feet after a nudge (null: the spot's own)
    readonly HashSet<int> _blind = new();  // spots of this session with no sight to the bot

    /// <summary>The spots skipped for no sight (none when every spot is so: he plays them all).</summary>
    int Blind => _blind.Count < (_d.Session?.Spots.Count ?? 0) ? _blind.Count : 0;

    /// <summary>After both are placed: true to go on with the spot; false when it starts again
    /// (a door removed) or was skipped.</summary>
    bool Look(CCSPlayerController me, CCSPlayerController bot, Spot s, Tally tally)
    {
        _at = null;
        if (s.Me.Pos is not { Length: 3 } m || s.Killer.Pos is not { Length: 3 } k
            || me.PlayerPawn.Value is not { } mp || bot.PlayerPawn.Value is not { } bp)
        {
            _sight = "untraced";
            return true;
        }
        var chest = new Vector3(k[0], k[1], k[2] + ChestZ);
        var look = Sight.Check(new Vector3(m[0], m[1], m[2]), chest, mp, bp);
        var how = look.How == "door" && _doors >= MaxDoors ? "blocked" : look.How;
        (_sight, _nudge) = (how, look.Nudge);
        _d.Trace($"spot {tally.Current + 1}: sight {look.How}" + (look.Nudge > 0 ? $", nudged {look.Nudge:0} u" : "")
                 + (look.Hit is { } h && look.How != "clear" ? $", {h} in the way" : ""));
        if (how != "door") _doors = 0;
        switch (how)
        {
            case "door":
                _doors++;
                look.Door!.Remove();
                Later(0.2f);  // the trace again once the door is gone
                return false;
            case "nudged" when look.Feet is { } f:
                _at = f;
                var (pitch, yaw) = Patterns.Angles(f with { Z = f.Z + 64f }, chest);
                Game.Place(me, new Side { Pos = new[] { f.X, f.Y, f.Z }, Ang = new[] { pitch, yaw } });
                return true;
            case "blocked":
                _blind.Add(tally.Current);
                if (_blind.Count >= (_d.Session?.Spots.Count ?? 0)) return true;  // every spot: play it anyway
                _d.Row(new Dictionary<string, object?>
                {
                    ["event"] = "blocked", ["spot"] = tally.Current + 1, ["label"] = s.Label, ["dist"] = s.Dist, ["weapon"] = s.Weapon,
                });
                _d.Flash($"Spot {tally.Current + 1} skipped: no line of sight\n{s.Label}: he cannot be seen from your spot", PauseS);
                tally.Skip();
                if (_d.Session is { } ss && tally.Done(ss.Laps, Blind)) { Finish("complete"); return false; }
                _phase = Phase.Pause;
                Later(0.2f);
                return false;
            default:
                return true;
        }
    }

    /// <summary>The spray's bullets that stopped short on the line to his chest.</summary>
    int Short(IReadOnlyList<Shot> shots) => Chest() is { } c ? Sight.Short(shots, c) : 0;

    static string BlockedText(int shortN, int n) =>
        $"BLOCKED: {shortN}/{n} stopped short\nSomething is between you and him. F6 = back on the spot";

    static void SetHealth(CCSPlayerController c, int hp)
    {
        if (c.PlayerPawn.Value is not { } pawn) return;
        pawn.Health = hp;
        Utilities.SetStateChanged(pawn, "CBaseEntity", "m_iHealth");
    }

    /// <summary>The reserve kept full; the magazine is his to reload.</summary>
    void TopUp()
    {
        if (Gun() is not { } w) return;
        w.ReserveAmmo[0] = w.GetVData<CCSWeaponBaseVData>()?.PrimaryReserveAmmoMax ?? 90;
        Utilities.SetStateChanged(w, "CBasePlayerWeapon", "m_pReserveAmmo");
    }
}
