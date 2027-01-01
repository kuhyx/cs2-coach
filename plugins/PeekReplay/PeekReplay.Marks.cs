// PeekReplay: a leftover "saw you" is not a sighting (review 1798832836, Apartments rep 1: the game's spotted
// mark said the killer saw him at 0.00 s, after a rep that ended without his death; the fight began at once,
// the leash held the killer at his start (625 pulls in 12 s), his head never showed, and it was logged
// timeout_noshot against the gate). Each rep clears the marks of him and both bots, and the killer's mark on
// him counts only once it has read false in this rep (after the teleport's SettleS) or a head trace from the
// killer to him is clear (XhairReplay/Sight.cs). The row's "mark_refused" says a mark was not believed.
// Self-test: the staged stuck rep (Stuck.cs) puts such a leftover mark on him for its first second.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Memory;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    const float TestStaleS = 1f;   // self-test: the leftover mark is held this long into the stuck rep
    bool _markWasOff;              // the killer's mark on him has been false (or traced) in this rep
    bool _markRefused;             // a mark was true without either: not believed

    /// <summary>A new rep (ResetStuck): nobody has spotted anybody yet.</summary>
    void ClearMarks()
    {
        _markWasOff = _markRefused = false;
        foreach (var c in new[] { _d.Me(), _d.Bot(), OtherBot() })
            if (c?.PlayerPawn.Value is { } pawn)
            {
                var mask = pawn.EntitySpottedState.SpottedByMask;
                mask[0] = mask[1] = 0;
                pawn.EntitySpottedState.Spotted = false;
                MarksChanged(pawn);
            }
    }

    static void MarksChanged(CCSPlayerPawn pawn) => Utilities.SetStateChanged(pawn, "CCSPlayerPawn",
        "m_entitySpottedState", Schema.GetSchemaOffset("EntitySpottedState_t", "m_bSpottedByMask"));

    /// <summary>The killer has seen him ("saw you"), by a mark of this rep.</summary>
    bool KillerSawMe(CCSPlayerController me, CCSPlayerController bot)
    {
        if (!Game.Spotted(me, bot))
        {
            _markWasOff |= Server.CurrentTime >= _settleUntil;
            return false;
        }
        _markWasOff |= XhairReplay.Sight.HeadVisible(bot, me) == true;
        _markRefused |= !_markWasOff;
        return _markWasOff;
    }

    /// <summary>Self-test, every tick of the stuck rep: the mark left over from the rep before.</summary>
    void TestStaleMark(float now)
    {
        if (!_testStuck || now - _repStart >= TestStaleS || _d.Bot() is not { Slot: >= 0 and < 64 } bot
            || _d.Me()?.PlayerPawn.Value is not { } pawn) return;
        pawn.EntitySpottedState.SpottedByMask[bot.Slot / 32] |= 1u << (bot.Slot % 32);
        MarksChanged(pawn);
    }
}
