// Who is "me" and who is the killer, and the headless self-test (session.json "test": true,
// run by tools/peekserver/e2e.py): a CT bot plays me, so the whole loop (replay, real fight,
// death and headshot events, results, spots cleared, session complete) runs with no player.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using Microsoft.Extensions.Logging;

namespace PeekReplay;

public sealed partial class PeekReplay
{
    static bool s_test;

    static CCSPlayerController? Me() => s_test
        ? Utilities.GetPlayers().FirstOrDefault(p => p.IsValid && p.IsBot && p.Team == CsTeam.CounterTerrorist)
        : Utilities.GetPlayers().FirstOrDefault(p => p.IsValid && !p.IsBot && !p.IsHLTV && p.Connected == PlayerConnectedState.Connected);

    static CCSPlayerController? Bot() =>
        Utilities.GetPlayers().FirstOrDefault(p => p.IsValid && p.IsBot && !p.IsHLTV && (!s_test || p.Team != CsTeam.CounterTerrorist));

    static bool IsMe(CCSPlayerController? p) => p != null && Me() is { } m && p.Index == m.Index;

    static bool IsKiller(CCSPlayerController? p) => p != null && Bot() is { } b && p.Index == b.Index;

    /// <summary>Self-test: add the bot that plays me (the killer bot is on T by bot_join_team), then go.</summary>
    void TestStart()
    {
        // Bots only stay in a server with no human when told so; bot_add_* raise the quota.
        foreach (var c in new[] { "bot_join_after_player 0", "bot_kick", "bot_quota 0", "bot_add_t", "bot_add_ct" })
            Server.ExecuteCommand(c);
        AddTimer(4f, StartRep, TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>A line in the server console, in the self-test only (what the e2e run is doing).</summary>
    void Trace(string msg)
    {
        if (s_test) Logger.LogInformation("PeekReplay test: {Msg}", msg);
    }
}
