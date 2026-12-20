// PeekReplay: the difficulty ladder in game (the rule: Stage.cs). Below Top the killer and a second enemy fight
// without a helmet (EquipKiller, Staged) and react LowReactX slower (Slowed, PeekReplay.Jitter.cs's Vary). Each rep
// row logs "stage" (the rep's), "stage_moved" (+1 up, -1 down, 0), "stage_win" (a ladder 'W') and "killer_helmet" (read off his pawn a tick
// after Equip). A step adds a line to the rep's result flash (StageText, with HintText): no new HUD line, the stage
// itself sits on the "last 3" line. Self-test: the session's last spot starts at stage 0 (NewProgress), and the
// session ends only once a spot went up (TestStaged, PeekReplay.Test.cs), so the e2e sees both stages.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using DrillCore;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    bool? _killerHelmet;  // this rep's, read a tick after Equip
    int? _repStage;       // this rep's stage, at Place
    bool _testRaised;     // self-test: a spot went up a stage

    /// <summary>The session's progress (OnSession, before a hot reload's Load); the self-test's last spot starts low.</summary>
    Progress? NewProgress()
    {
        if (_d.Session is not { } s) return null;
        var p = new Progress(s.Spots.Count, s.WinsNeeded, s.LapWins, s.StartSpot - 1);
        if (_d.Test && p.Count > 1) p.Stage[p.Count - 1] = 0;
        if (_d.Test) (p.Cap, p.Slump) = (Progress.TestCap, Progress.NoSlump);  // Park.cs, Slump.cs
        p.BackInit(s.Spots);  // Back.cs
        return p;
    }

    /// <summary>An enemy bot's side: Sturdy (self-test: as in the match), without its helmet below Top.</summary>
    Side Staged(Side k)
    {
        var s = _d.Test ? k : Game.Sturdy(k);
        return _progress?.Low != true ? s
            : new Side { Weapon = s.Weapon, Health = s.Health, Armor = s.Armor, Helmet = false, Pos = s.Pos, Ang = s.Ang };
    }

    /// <summary>Place: the killer equipped for the spot's stage; his helmet read back a tick later for the row.</summary>
    void EquipKiller(CCSPlayerController bot, Spot s)
    {
        Game.Equip(bot, Staged(s.Killer));
        _repStage = _progress?.Stage[_progress.Current];
        _killerHelmet = null;
        var rep = _repStart;
        Server.NextFrame(() =>
        {
            if (rep != _repStart || !bot.IsValid || bot.PlayerPawn.Value is not { ItemServices: { } items }) return;
            _killerHelmet = new CCSPlayer_ItemServices(items.Handle).HasHelmet;
        });
    }

    /// <summary>This rep's timing of the killer: his reaction LowReactX slower below Top.</summary>
    Timing Slowed(Timing t) => _progress?.Low == true ? t with { ReactS = t.ReactS * Progress.LowReactX } : t;

    /// <summary>The rep row's (after Record, before Next): an away rep, not recorded, moved nothing.</summary>
    Dictionary<string, object?> StageRow()
    {
        var now = _progress is { Count: > 0 } p ? p.Stage[p.Current] : Progress.Top;
        var was = _repStage ?? now;
        _testRaised |= _d.Test && now > was;
        return new() { ["stage"] = was, ["stage_moved"] = now - was, ["stage_win"] = _progress?.StageWin, ["killer_helmet"] = _killerHelmet, ["back_from_rest"] = _progress?.BackWhy(_progress.Current) };
    }

    /// <summary>The result flash's line when this rep moved its spot a stage.</summary>
    string StageText() => _progress?.Moved switch
    {
        1 => "\nUp: helmet on, full speed: a win here clears it now",
        -1 => $"\nNo win in {Progress.DropReps}: no helmet, slower bot until {Progress.RaiseWins} wins in {Progress.RaiseReps}",
        _ => "",
    };

    bool TestStaged => !_d.Test || _testRaised;
}
