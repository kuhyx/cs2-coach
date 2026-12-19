// PeekReplay: no shooting between reps (idea 1797596495-4; review 1797596495: 412 shots in the
// session's key log, only 167 of them in reps, the rest in the pause, the away wait and menus).
// While no rep runs (the pause after a rep, the away wait, before the first rep, after the session)
// his weapons are held safe each tick from the rep's end on (RepOver; DrillCore/Safety.cs, shared with
// XhairReplay): empty, no attack, the knife's too. His presses then are idle clicks: the HUD says "idle N" and each rep row
// tells the pause before it: "idle", "idle_fired" (shots that still went off, 0) and "idle_armed"
// (could he fire as the rep began, before its fresh gun from Place's Game.Equip: false). The
// session's end row has the total "idle". Self-test: the bot playing me "presses" attack once in
// a pause (coach.safety checks).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    Safety _safety = new();  // a new one each session
    Dictionary<string, object?> _idleRow = new();  // the pause before this rep (Safety.Take)

    /// <summary>A tick with no rep running: his weapons held safe, his presses counted.</summary>
    void Unarmed()
    {
        if (_progress == null) return;
        _safety.Hold(_d.Me(), press: _d.Test && _phase != Phase.Idle && _safety.Total == 0 && Server.TickCount % 8 < 4);
    }

    /// <summary>A rep ends (EndRep, Restart): the bots stop and his weapons are held safe at once, not from the next
    /// tick's Unarmed: a shot the bot playing me fired in the tick after a timeout went off between reps (a ship run of
    /// 26d500c: "idle_fired" 1 after a timeout_hit, the shot traced 20 ms after the rep's end).</summary>
    void RepOver()
    {
        Server.ExecuteCommand("bot_stop 1");
        Unarmed();
    }

    /// <summary>His shot while no rep runs: it should not go off (counted as "idle_fired").</summary>
    void IdleFire(EventWeaponFire e)
    {
        if (_phase is not (Phase.Replay or Phase.Fight) && _d.IsMe(e.Userid))
        {
            _safety.Fired++;
            _d.Trace($"a shot went off between reps: {e.Weapon}");
        }
    }

    /// <summary>The HUD's idle line, between reps once he clicked there.</summary>
    string IdleHud() => _phase is (Phase.Pause or Phase.Wait or Phase.Idle) && _safety.Total > 0
        ? $"\nidle {_safety.Total}: no shooting between reps" : "";
}
