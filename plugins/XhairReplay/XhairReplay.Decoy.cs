// XhairReplay: an angle spot's decoy (idea 1797709033595-0, round review 1797709033595: "I did not
// consider lower tunnel rush"). A spot with a "decoy" (coach.xhairdecoy: match_deg over 30) sends the
// bot from the killer's side or the decoy's, 50/50 each rep; the row logs "from" (killer|decoy) and
// "from_fit": false when the decoy found no open floor (Decoy.cs) and the killer came. The HUD says
// nothing of it: he must not know which way (one instruction line, one result line). The self-test
// alternates killer, decoy so one lap sees both.
using System.Numerics;
using DrillCore;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    readonly Random _coin = new();
    int _flips;                                            // the self-test's alternation
    Side? _side;                                           // where this rep's bot stands (null: the killer's)
    Dictionary<string, object?> _fromRow = new();          // the row's "from" fields

    /// <summary>The side the bot comes from this rep: the killer's, or the decoy's traced place.</summary>
    Side BotSide(Spot s) => _side ?? s.Killer;

    /// <summary>Draws this rep's side (StartRep): a spot with no decoy is the killer's, no row field.</summary>
    void ChooseSide(Spot s)
    {
        _side = null;
        _fromRow = new();
        if (s.Decoy is not { Pos: { Length: 3 } want } decoy || s.Me.Pos is not { Length: 3 } at) return;
        var wantDecoy = _d.Test ? _flips++ % 2 == 1 : _coin.Next(2) == 1;
        var feet = new Vector3(at[0], at[1], at[2]);
        Vector3? fit = null;
        if (wantDecoy && _d.Me()?.PlayerPawn.Value is { } pawn) fit = Way.Find(feet, new Vector3(want[0], want[1], want[2]), pawn);
        if (fit is { } p)
            _side = new Side { Weapon = decoy.Weapon, Health = decoy.Health, Armor = decoy.Armor, Helmet = decoy.Helmet,
                               Pos = new[] { p.X, p.Y, p.Z }, Ang = Way.Facing(p, feet) };
        _fromRow["from"] = _side == null ? "killer" : "decoy";
        if (wantDecoy && _side == null) _fromRow["from_fit"] = false;
        _d.Trace($"from {_fromRow["from"]}{(wantDecoy && _side == null ? " (the decoy fit no floor)" : "")}");
    }
}
