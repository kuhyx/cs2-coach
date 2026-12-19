// XhairReplay: no shooting between reps (idea 1797519772-8; review 1797519772: 143 of his 239
// shots were idle, fired in the pause instead of reading the board). While no rep runs (the pause
// with its picture, before the first rep, after the session) his weapons are held safe each tick
// (DrillCore/Safety.cs): empty, no attack. His presses then are idle clicks: the HUD says
// "idle N" and each rep row tells its pause: "idle", "idle_fired" (shots that still went off, 0)
// and "idle_armed" (could he fire as the rep began, before its fresh gun: false). The session's
// end row has the total "idle". Self-test: the bot playing him "presses" attack once in a pause.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    Safety _safety = new();  // a new one each session
    Dictionary<string, object?> _idleRow = new();  // the pause before this rep (Safety.Take)

    /// <summary>A tick with no rep running: his weapons held safe, his presses counted.</summary>
    void Unarmed()
    {
        if (_tally == null) return;
        _safety.Hold(_d.Me(), press: _d.Test && _tally.Reps >= 1 && _safety.Total == 0 && Server.TickCount % 8 < 4);
    }

    /// <summary>A rep ends (EndRep, Restart, he left): the bot stops and his weapons are held safe at once, not from
    /// the next tick's Unarmed, so a shot in the tick after a rep's end in OnTick (a timeout) can't go off between
    /// reps (as in the peek drill, 6b293d8).</summary>
    void RepOver()
    {
        Server.ExecuteCommand("bot_stop 1");
        Unarmed();
    }

    /// <summary>His shot while no rep runs: it should not go off (counted as "idle_fired").</summary>
    void IdleFire(EventWeaponFire e)
    {
        if (_phase is (Phase.Pause or Phase.Idle or Phase.Done) && _d.IsMe(e.Userid))
        {
            _safety.Fired++;
            _d.Trace($"a shot went off between reps: {e.Weapon}");
        }
    }

    /// <summary>The HUD's idle line, outside reps once he clicked there.</summary>
    string IdleHud() => _phase is (Phase.Pause or Phase.Idle) && _safety.Total > 0
        ? $"idle {_safety.Total}: no shooting between reps, read the board\n" : "";
}
