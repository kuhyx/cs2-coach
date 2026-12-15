// Who is "me" and who is the bot. Normally me is the human who joined; in the self-test
// (session.json "test": true, run by tools/peekserver/e2e.py) a CT bot plays me, so the
// whole drill runs with no player. The bot is the first other bot (not GOTV).
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Utils;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    public CCSPlayerController? Me() => Test
        ? Utilities.GetPlayers().FirstOrDefault(p => p.IsValid && p.IsBot && !p.IsHLTV && p.Team == CsTeam.CounterTerrorist)
        : Utilities.GetPlayers().FirstOrDefault(p => p.IsValid && !p.IsBot && !p.IsHLTV && p.Connected == PlayerConnectedState.Connected);

    public CCSPlayerController? Bot() =>
        Utilities.GetPlayers().FirstOrDefault(p => p.IsValid && p.IsBot && !p.IsHLTV && (!Test || p.Team != CsTeam.CounterTerrorist));

    public bool IsMe(CCSPlayerController? p) => p != null && Me() is { } m && p.Index == m.Index;

    public bool IsBot(CCSPlayerController? p) => p != null && Bot() is { } b && p.Index == b.Index;
}
