// DrillCore: what every drill plugin on the local server shares (plugins/*/ link these
// files with <Compile Include="../DrillCore/*.cs" />; tools/peekserver/install.sh builds them).
// This file: the session file's common part and plain helpers, no game types.
using System.Text.Json;
using System.Text.Json.Serialization;

namespace DrillCore;

/// <summary>The common part of csgo/&lt;plugin&gt;/session.json (written by coach.serverdrills).
/// A drill's own session class derives from it and adds its fields.</summary>
public class DrillSession
{
    [JsonPropertyName("id")] public string Id { get; set; } = "";
    [JsonPropertyName("map")] public string Map { get; set; } = "";
    [JsonPropertyName("minutes")] public float Minutes { get; set; } = 10;
    /// <summary>Headless self-test (tools/peekserver/e2e.py): a CT bot plays me.</summary>
    [JsonPropertyName("test")] public bool Test { get; set; }
    /// <summary>Self-test only: the game runs this many times faster (host_timescale, a cheat:
    /// only the test server's session has it; coach.serverdrills.SelfTest.timescale).</summary>
    [JsonPropertyName("timescale")] public float Timescale { get; set; } = 1;

    /// <summary>One key per spot/route, in the drill's list (coach.skipped.keys): a skip row names the spot by it.</summary>
    [JsonPropertyName("keys")] public List<string> Keys { get; set; } = new();
    /// <summary>Spots (0-based) skipped before a crash, in a plan kept as it was (coach.skipped.drop).</summary>
    [JsonPropertyName("gone")] public List<int> Gone { get; set; } = new();
    /// <summary>Self-test only: the bot "types" !skip once, after this many rep rows (0: never; coach.strafeflow.test_stage).</summary>
    [JsonPropertyName("test_skip")] public int TestSkip { get; set; }

    public static T? Load<T>(string path) where T : DrillSession
    {
        try
        {
            return JsonSerializer.Deserialize<T>(File.ReadAllText(path));
        }
        catch (Exception e) when (e is IOException or JsonException or UnauthorizedAccessException)
        {
            return null;
        }
    }
}

public static class DrillKit
{
    /// <summary>Every drill's server settings: no warmup, no team intro (its third-person "FIRST
    /// HALF" cinematic took 7 s of a session, 2026-12-17), no round end, no buying, the human on CT.
    /// A drill adds its own (bots, weapons) after these.</summary>
    public static readonly string[] ServerCommands =
    {
        "sv_cheats 1", "sv_hibernate_when_empty 0", "mp_freezetime 0", "mp_do_warmup_period 0", "mp_warmuptime 0",
        "mp_team_intro_time 0", "mp_warmup_end", "mp_roundtime 60", "mp_roundtime_defuse 60", "mp_roundtime_hostage 60", "mp_timelimit 0",
        "mp_ignore_round_win_conditions 1", "mp_respawn_on_death_ct 0", "mp_respawn_on_death_t 0",
        "mp_autoteambalance 0", "mp_limitteams 0", "mp_autokick 0", "mp_humanteam CT", "mp_force_pick_time 1",
        "mp_death_drop_gun 0", "mp_death_drop_grenade 0", "mp_buytime 0", "mp_buy_anywhere 0", "mp_free_armor 0",
        "mp_give_player_c4 0", "mp_ct_default_secondary \"\"", "mp_t_default_secondary \"\"",
        // A bot keeps the difficulty it joined with (the map's quota bot joins at 2 from
        // gamemode_competitive.cfg): a drill that wants Expert sets bot_difficulty 3, then
        // bot_kick, and its quota brings an Expert in. Nor does one get easier when it outscores
        // him (kuhy, 2026-12-17: "make the bots have hardest difficulty they can have").
        "bot_autodifficulty_threshold_high 20",
    };

    /// <summary>Unix time in seconds (the coach's clock; result lines carry it as "t").</summary>
    public static double Now() => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() / 1000.0;

    /// <summary>Seconds as m:ss (never below 0:00).</summary>
    public static string Clock(double s)
    {
        var t = TimeSpan.FromSeconds(Math.Max(0, s));
        return $"{(int)t.TotalMinutes}:{t.Seconds:00}";
    }
}
