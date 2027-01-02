// The drill-independent half of a drill plugin, as an object the plugin owns (not a base
// class: CounterStrikeSharp takes the first public IPlugin type of the assembly, abstract
// or not). It loads csgo/<plugin name lowercased>/session.json on map start, runs the
// server settings, starts the self-test bots, writes ready.json once the map is up (the
// coach waits for it; again with "joined" once a player is in), moves a joining player to
// CT, appends result lines to results.jsonl (each with t, session, map) and keeps the clock.
// It records the session's GOTV demo (Record: from the settings until the drill finishes
// or the coach's stop.json).
//
//   _d = new Drill<MySession>(this) { DrillCommands = ..., NoSession = ..., OnSession = ...,
//                                     Begin = StartRep, HudBody = HudBody };
//   ... register the drill's own events ...
//   _d.Load(hotReload);   // last
//
// Hot reload (tools/peekserver/install.sh --plugin while a drill runs: CounterStrikeSharp
// reloads a plugin whose dll changed): the session is read again, the clock kept (clock.json),
// and if he is already in, the reps start again with the new code.
using System.Text.Json;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using Microsoft.Extensions.Logging;

namespace DrillCore;

public sealed partial class Drill<TSession> where TSession : DrillSession
{
    readonly BasePlugin _p;

    /// <summary>The data folder the coach and the plugin share: game/csgo/&lt;plugin name lowercased&gt;.</summary>
    public string Dir { get; }
    /// <summary>This map's session, or null (none, or written for another map).</summary>
    public TSession? Session { get; private set; }
    /// <summary>Self-test: a CT bot plays me (Me() is that bot).</summary>
    public bool Test { get; private set; }
    /// <summary>Another drill plugin has this map's session: this one stays silent.</summary>
    public bool Elsewhere { get; private set; }
    /// <summary>When the first rep began: the session's minutes count from there. Kept in
    /// clock.json, so a hot reload of the plugin does not start the clock again.</summary>
    public double? Started
    {
        get => _started;
        set
        {
            _started = value;
            _startedGt = value is null ? null : Server.CurrentTime;
            if (value is { } t && Session is { } s)
                File.WriteAllText(Path.Combine(Dir, "clock.json"),
                    JsonSerializer.Serialize(new { session = s.Id, started = t, started_gt = _startedGt }));
        }
    }
    double? _started;
    /// <summary>Server.CurrentTime then: a self-test's clock counts game time (Played.cs).</summary>
    double? _startedGt;

    /// <summary>The drill's server commands, run after DrillKit.ServerCommands.</summary>
    public string[] DrillCommands { get; init; } = Array.Empty<string>();
    /// <summary>Self-test bots added after the kick: by default the bot opponent (T) and me (CT).</summary>
    public string[] TestBots { get; init; } = { "bot_add_t", "bot_add_ct" };
    public float TestDelay { get; init; } = 4f;
    /// <summary>Called on map start once Session is set (null or not): reset the drill's state.</summary>
    public Action<string> OnSession { get; init; } = _ => { };
    /// <summary>Start (or resume) play: after a player joined, or the self-test bots are in.</summary>
    public Action Begin { get; init; } = () => { };

    public Drill(BasePlugin plugin)
    {
        _p = plugin;
        Dir = Path.GetFullPath(Path.Combine(plugin.ModuleDirectory, "..", "..", "..", "..",
            plugin.ModuleName.ToLowerInvariant()));
        Directory.CreateDirectory(Dir);
    }

    /// <summary>Hook map start and player joins; call it last in the plugin's Load.</summary>
    public void Load(bool hotReload)
    {
        _p.RegisterListener<Listeners.OnMapStart>(MapStart);
        _p.RegisterEventHandler<EventPlayerConnectFull>(OnConnect);
        _p.RegisterListener<Listeners.CheckTransmit>(Marks.OffTv);  // marks for him, not for the demo
        if (BigHud) _p.RegisterListener<Listeners.OnTick>(ScreenText.Follow);
        if (HudPhase != null) _p.RegisterListener<Listeners.OnTick>(DrawOnPhase);  // Hud.cs
        LoadChat();   // Chat.cs: his chat to Claude, its answers back
        LoadSkip();   // Skip.cs: !skip, the spot never comes back
        if (hotReload) Reloaded();
    }

    /// <summary>A hot reload mid-session: the same session and clock, and play goes on.</summary>
    void Reloaded()
    {
        Setup(Server.MapName, false);
        if (Session is not { } s) return;
        try
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(Dir, "clock.json")));
            if (doc.RootElement.GetProperty("session").GetString() == s.Id)
            {
                _started = doc.RootElement.GetProperty("started").GetDouble();
                TookOver = true;
                if (doc.RootElement.TryGetProperty("started_gt", out var gt) && gt.ValueKind == JsonValueKind.Number)
                    _startedGt = gt.GetDouble();
            }
        }
        catch (Exception ex) when (ex is IOException or JsonException or KeyNotFoundException or InvalidOperationException)
        {
            // no clock yet: it starts with the first rep
        }
        if (Test) return;  // its bot goes on by itself (Setup's StartTest); its clock kept too, as his
        _p.AddTimer(2.5f, () =>
        {
            if (Me() == null) return;  // nobody in: OnConnect starts it
            Trace("reloaded: play goes on");
            Ready(true);
            Go();
        }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    /// <summary>This build took the session over from the one before it, a rep begun (a hot reload mid-session). Not a
    /// plugin loaded before the session's first rep, nor a map started twice: both find the same session, even its state.</summary>
    public bool TookOver { get; private set; }

    void MapStart(string map) => Setup(map, true);

    void Setup(string map, bool record)
    {
        Session = DrillSession.Load<TSession>(Path.Combine(Dir, "session.json"));
        if (Session != null && Session.Map != map) Session = null;
        Test = Session?.Test == true;
        Elsewhere = Session == null && Directory.EnumerateDirectories(Path.GetDirectoryName(Dir)!)
            .Any(d => d != Dir && DrillSession.Load<DrillSession>(Path.Combine(d, "session.json"))?.Map == map);
        Started = null;
        TookOver = false;
        DropStaleReplies();   // ChatScope.cs
        _offAt = default; PollSwitches();   // Switch.cs: what he switched off holds in the next session too
        LoadGone();   // Skip.cs
        OnSession(map);
        AddTimer(1f, () =>
        {
            // Only the drill with a session sets the server up: every drill plugin is loaded.
            if (Session is not { } s) return;
            foreach (var c in DrillKit.ServerCommands.Concat(DrillCommands)) Server.ExecuteCommand(c);
            if (Test && s.Timescale > 1) StartPace(s.Timescale);  // Pace.cs
            if (record) Record();
            if (Test) StartTest();
            _p.AddTimer(1f, () => Ready(false));
        });
        _p.AddTimer(0.5f, Hud, TimerFlags.REPEAT | TimerFlags.STOP_ON_MAPCHANGE);
        _p.AddTimer(0.5f, PollStop, TimerFlags.REPEAT | TimerFlags.STOP_ON_MAPCHANGE);
        _p.AddTimer(1f, PollChat, TimerFlags.REPEAT | TimerFlags.STOP_ON_MAPCHANGE);
        if (Test) _p.AddTimer(0.1f, () => { PollTestSkip(); PollPace(); }, TimerFlags.REPEAT | TimerFlags.STOP_ON_MAPCHANGE);  // Skip.cs, Pace.cs
    }

    /// <summary>The session's GOTV demo (the server runs tv_enable 1): his view and the bots',
    /// csgo/cs2coach_&lt;plugin&gt;_&lt;time&gt;.dem; the coach moves it to demos/drills/ (coach.recording).
    /// Self-tests write cs2test_*, which the coach leaves alone.</summary>
    void Record()
    {
        var name = $"{(Test ? "cs2test" : "cs2coach")}_{_p.ModuleName.ToLowerInvariant()}_{DateTime.Now:yyyyMMdd_HHmmss}";
        Server.ExecuteCommand($"tv_record {name}");
        Trace($"demo {name}");
    }

    /// <summary>End the demo (a hot reload keeps the old one going, so always ask the server).</summary>
    public void StopRecord()
    {
        Server.ExecuteCommand("tv_stoprecord");
        Trace("demo stopped");
    }

    /// <summary>stop.json: the coach is about to stop the server (coach.peekserver.end_demo).</summary>
    void PollStop()
    {
        var flag = Path.Combine(Dir, "stop.json");
        if (_closing || !File.Exists(flag)) return;
        StopRecord();
        var last = Closing();
        if (last == "") { File.Delete(flag); return; }
        // the coach kills the server once the flag is gone (at most 3 s on, coach.peekserver): held, so he reads it
        _closing = true;
        Flash(last, ClosingS);
        Hud();
        AddTimer(ClosingS, () => { _closing = false; File.Delete(flag); });
    }

    const float ClosingS = 2f;
    bool _closing;
    /// <summary>The sentence shown as the coach closes the session ("": none).</summary>
    public Func<string> Closing { get; init; } = () => "";

    void AddTimer(float s, Action a) => _p.AddTimer(s, a, TimerFlags.STOP_ON_MAPCHANGE);

    HookResult OnConnect(EventPlayerConnectFull e, GameEventInfo info)
    {
        var p = e.Userid;
        if (p == null || p.IsBot || p.IsHLTV || Session == null) return HookResult.Continue;
        _p.AddTimer(1f, () => { if (p.IsValid && p.Team != CsTeam.CounterTerrorist) p.ChangeTeam(CsTeam.CounterTerrorist); });
        _p.AddTimer(2.5f, Go);
        Ready(true);
        return HookResult.Continue;
    }

    /// <summary>ready.json: the map is up with this session; `joined`: a player is in.</summary>
    void Ready(bool joined)
    {
        if (Session is not { } s) return;
        File.WriteAllText(Path.Combine(Dir, "ready.json"),
            JsonSerializer.Serialize(new { session = s.Id, map = s.Map, t = DrillKit.Now(), joined }));
    }

    /// <summary>Begin once the round is live: in the freeze period no one moves or shoots,
    /// and the first round after the warmup still has the game mode's freeze time.</summary>
    void Go()
    {
        var proxy = Utilities.FindAllEntitiesByDesignerName<CCSGameRulesProxy>("cs_gamerules").FirstOrDefault();
        var rules = proxy?.GameRules;
        if (rules is { FreezePeriod: true } || rules is { WarmupPeriod: true })
        {
            Trace("waiting for the round to go live");
            AddTimer(0.5f, Go);
            return;
        }
        if (proxy != null && rules is { RoundTime: < RoundS }) HoldClock(proxy, rules);
        Begin();
    }

    /// <summary>The whole session is one round (mp_ignore_round_win_conditions 1: it never
    /// ends, so no freeze time comes back). mp_roundtime 60 only reaches the next round: this
    /// one kept the game mode's 1:55 and its clock sat at 0:00 for the rest of the session
    /// (review 1797511349), so it gets the 60 minutes here.</summary>
    void HoldClock(CCSGameRulesProxy proxy, CCSGameRules rules)
    {
        rules.RoundTime = RoundS;
        Utilities.SetStateChanged(proxy, "CCSGameRulesProxy", "m_pGameRules");
        Trace($"round clock {RoundS / 60} min");
    }

    const int RoundS = 3600;  // mp_roundtime's top, 60 min

    /// <summary>Self-test: the bots that play, then go.</summary>
    void StartTest()
    {
        // Bots only stay in a server with no human when told so; bot_add_* raise the quota.
        foreach (var c in new[] { "bot_join_after_player 0", "bot_kick", "bot_quota 0" }) Server.ExecuteCommand(c);
        // The kick frees the slots a frame later: added at once, they find a full server
        // (4 slots, filled by the map's and the drill's quota bots) and none joins.
        AddTimer(0.5f, () => { foreach (var c in TestBots) Server.ExecuteCommand(c); });
        AddTimer(TestDelay, Go);
    }

    /// <summary>One line in results.jsonl: t, session, map, then `fields`.</summary>
    public void Row(Dictionary<string, object?> fields)
    {
        if (Session == null) return;
        var row = new Dictionary<string, object?> { ["t"] = DrillKit.Now(), ["session"] = Session.Id, ["map"] = Session.Map };
        foreach (var (k, v) in fields) row[k] = v;
        if (_off.Count > 0) row["switched_off"] = _off.Order().ToList();   // Switch.cs
        if (fields.TryGetValue("event", out var ev) && ev is "complete" or "timeup") StopRecord();
        Keep();  // its tally on disk before the row (Keep.cs)
        TestSkip(fields);  // Skip.cs: the self-test's one !skip
        try
        {
            File.AppendAllText(Path.Combine(Dir, "results.jsonl"), JsonSerializer.Serialize(row) + "\n");
        }
        catch (IOException ex)
        {
            _p.Logger.LogWarning("{Name}: could not write a result: {Message}", _p.ModuleName, ex.Message);
        }
    }

    // TimeUp(), SecondsLeft(): the coach's count of his active minutes (Played.cs)

    /// <summary>A line in the server console (the CSS logs): what the drill is doing. In live
    /// runs too: a live strafe run that stalled left no trace to read (2026-12-15).</summary>
    public void Trace(string msg) =>
        _p.Logger.LogInformation("{Name} {Mode}: {Msg}", _p.ModuleName, Test ? "test" : "live", msg);
}
