// SprayDrill: spray control at your own duel distances, with your own guns, on a local server.
//
// The coach writes csgo/spraydrill/session.json (coach.spraydrill: map, spots, minutes).
// Each spot: you stand where you stood when a killer opened fire on you in a match, facing
// where he stood, with the gun you had (or your main spray gun). A bot stands there, still,
// knife only, unkillable. From closer than 80 % of the spot's distance the gun does not fire
// (walking up to him made every bullet hit; kuhy): SprayDrill.Close.cs.
//
// A rep is one full magazine in one hold (kuhy): let go early, "released"; part-empty,
// "partial". He reloads (R); only the reserve is kept full. Each bullet is traced: the plugin
// learns each gun's pattern (Pattern.cs), draws the path to trace (green); after a spray his
// bullets (red) and, per ten bullets, hits and the fix in words. Each spot's line of sight to
// him is traced first (SprayDrill.Sight.cs); a spray into something in between is "blocked".
//
// One JSON line per spray in csgo/spraydrill/results.jsonl; coach.spraydrill scores it.
// F6 (css_spray_again) puts you back on the spot, F7 (css_spray_next) skips.
using System.Numerics;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Cvars;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using DrillCore;

namespace SprayDrill;

public sealed partial class SprayDrill : BasePlugin
{
    public override string ModuleName => "SprayDrill";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "cs2-coach";
    public override string ModuleDescription => "Spray control at your duel distances with your guns: a whole magazine in one hold, the pattern drawn";

    const float GapS = 0.3f;         // no shot this long: the spray is over
    const float PauseS = 2f;
    const float ShowS = 8f;          // a spray's result stays this long (or until the next spray)
    const float ChestZ = 48f;        // the chest over a standing player's feet: what the guide aims at
    const float PerfectU = 10f;      // every bullet in the angle this spans at the spot's distance: a perfect spray
    const float SlowStart = 0.3f, SlowStep = 0.1f;  // the time scale a gun starts at, and the step up per perfect spray
    const int TestMag = 8;           // self-test: the bot playing me does not hold a whole magazine
    const int BotHealth = 10000;     // the bot never dies (refilled on every hit)
    static readonly HashSet<int> OnTarget = new() { 1, 2, 3, 8 };  // head, chest, stomach, neck

    enum Phase { Idle, Ready, Pause, Done }

    Drill<Session> _d = null!;
    Tally? _tally;
    Phase _phase = Phase.Idle;
    readonly List<Shot> _shots = new();
    readonly List<bool> _hit = new();
    Patterns _patterns = null!;
    int _mag;
    bool _moved;
    float _lastShot;
    bool _pendingStart;

    public override void Unload(bool hotReload) => Marks.Clear();  // a reload: Marks.cs

    public override void Load(bool hotReload)
    {
        _d = new Drill<Session>(this)
        {
            DrillCommands = new[] { "bot_join_team T", "bot_quota_mode normal", "bot_difficulty 3", "bot_chatter off", "bot_quota 1", "bot_stop 1" },
            NoSession = "SprayDrill: no spray session for this map (start the drill from the coach)",
            OnSession = _ =>
            {
                _tally = _d.Session is { } s ? new Tally(s.Spots.Count, s.PerSpot, s.Need) : null;
                var k = _tally != null ? _d.Kept<Tally.Saved>() : null;
                if (k != null) _tally!.Load(k); else Carry();  // today's dropped sessions: SprayDrill.Carry.cs
                _testPast = _d.Test && k == null; _testTries = 0;  // self-test: the first rep from past the line
                _phase = Phase.Idle;
            },
            State = () => _tally?.Save(),
            Begin = StartSpot,
            HudBody = HudBody,
        };
        RegisterListener<Listeners.OnTick>(OnTick);
        RegisterEventHandler<EventPlayerHurt>(OnHurt);
        RegisterEventHandler<EventPlayerDeath>(OnDeath);
        RegisterEventHandler<EventWeaponFire>(OnFire);
        RegisterEventHandler<EventBulletImpact>(OnImpact);
        AddCommand("css_spray_again", "SprayDrill: back on the spot", (p, _) => Again(skip: false));
        AddCommand("css_spray_next", "SprayDrill: next spot", (p, _) => Again(skip: true));
        _patterns = new Patterns(Path.Combine(_d.Dir, "patterns.json"));
        _d.Load(hotReload);
    }

    Spot? Current => _d.Session is { Spots.Count: > 0 } s && _tally != null ? s.Spots[_tally.Current] : null;

    void StartSpot()
    {
        _pendingStart = false;
        if (_phase == Phase.Done || Current is not { } s) return;
        var me = _d.Me();
        var bot = _d.Bot();
        _d.Trace($"start spot: phase {_phase}, me {me?.PlayerName}/{me?.Team}, bot {bot?.PlayerName}/{bot?.Team}");
        if (me == null) return;
        if (bot == null)
        {
            Server.ExecuteCommand(_d.Test ? "bot_add_t" : "bot_quota 1");
            Later(1f);
            return;
        }
        if (me.Team != CsTeam.CounterTerrorist) me.ChangeTeam(CsTeam.CounterTerrorist);
        if (bot.Team != CsTeam.Terrorist) bot.ChangeTeam(CsTeam.Terrorist);
        if (!me.PawnIsAlive || !bot.PawnIsAlive)
        {
            if (!me.PawnIsAlive) me.Respawn();
            if (!bot.PawnIsAlive) bot.Respawn();
            Later(0.3f);
            return;
        }
        Game.Equip(me, new Side { Weapon = s.Weapon, Health = 100, Armor = 100, Helmet = true });
        bot.RemoveWeapons();
        bot.GiveNamedItem("weapon_knife");
        SetHealth(bot, BotHealth);
        if (_d.Test) SetHealth(me, BotHealth);  // the bot playing me is shot at by nobody, but to be sure
        Game.Place(me, s.Me);
        Game.Place(bot, s.Killer);
        if (!Look(me, bot, s, _tally!)) return;  // line of sight to him: SprayDrill.Sight.cs
        SetLine(s, _at);  // too close: SprayDrill.Close.cs
        Game.Freeze(bot, true);  // he stays put
        Game.Freeze(me, false);  // free to step out (spot 1: the door hid him; kuhy), but not closer
        // Self-test: the bot playing me needs its AI to shoot; the target cannot move or shoot.
        Server.ExecuteCommand(_d.Test ? "bot_stop 0" : "bot_stop 1");
        _shots.Clear();
        _hit.Clear();
        _d.Started ??= DrillKit.Now();
        _phase = Phase.Ready;
        SetScale(_d.Test ? 1f : _patterns.Speed(s.Weapon, SlowStart));
        AddTimer(0.1f, () => { if (me.IsValid) me.ExecuteClientCommandFromServer($"use {s.Weapon}"); });
        AddTimer(0.3f, () => { Marks.Clear(); Guide(); }, TimerFlags.STOP_ON_MAPCHANGE);
    }

    float _scale = 1f;

    /// <summary>Slow motion (kuhy: like the other spray maps): host_timescale, a cheat on our own server only.</summary>
    void SetScale(float x)
    {
        _scale = Math.Clamp(x, 0.1f, 1f);
        Server.ExecuteCommand($"sv_cheats 1; host_timescale {_scale:0.0#}");
    }

    CBasePlayerWeapon? Gun() => _d.Me()?.PlayerPawn.Value?.WeaponServices?.ActiveWeapon.Value;

    /// <summary>His eye and view now.</summary>
    (Vector3 Eye, float Pitch, float Yaw)? View()
    {
        var mp = _d.Me()?.PlayerPawn.Value;
        if (mp?.AbsOrigin is not { } o) return null;
        return (new Vector3(o.X, o.Y, o.Z + (mp.ViewOffset?.Z ?? 64f)), mp.EyeAngles.X, mp.EyeAngles.Y);
    }

    Vector3? Chest() => _d.Bot()?.PlayerPawn.Value?.AbsOrigin is { } b ? new Vector3(b.X, b.Y, b.Z + ChestZ) : null;

    static float Track() => ConVar.Find("view_recoil_tracking")?.GetPrimitiveValue<float>() ?? 0.45f;

    /// <summary>The green path for this spot's gun, if its pattern is known.</summary>
    bool Guide()
    {
        DrawLine();
        if (Current is not { } s || View() is not { } v || Chest() is not { } c) return false;
        if (_patterns.Get(s.Weapon, Mag()) is not { } offs) return false;
        Patterns.DrawGuide(v.Eye, c, offs, Track());
        return true;
    }

    int Mag() => _d.Test ? TestMag : Gun()?.GetVData<CBasePlayerWeaponVData>()?.MaxClip1 ?? 30;

    void Later(float s)
    {
        if (_pendingStart) return;
        _pendingStart = true;
        AddTimer(s, StartSpot, TimerFlags.STOP_ON_MAPCHANGE);
    }

    HookResult OnFire(EventWeaponFire e, GameEventInfo info)
    {
        if (_phase != Phase.Ready || !_d.IsMe(e.Userid) || e.Weapon.Contains("knife")) return HookResult.Continue;
        var now = Server.CurrentTime;
        if (_shots.Count > 0 && now - _lastShot > GapS) EndSpray();
        if (View() is not { } v) return HookResult.Continue;
        if (_shots.Count == 0)  // a new spray: the path again, last spray's marks gone
        {
            _mag = Mag();
            _moved = false;
            Marks.Clear();
            Guide();
        }
        if (Close(v.Eye)) _moved = true;  // walked up to him: up close every bullet hits
        _shots.Add(new Shot(v.Eye, v.Pitch, v.Yaw, null));
        _hit.Add(false);
        _lastShot = now;
        return HookResult.Continue;
    }

    HookResult OnImpact(EventBulletImpact e, GameEventInfo info)
    {
        // The first impact of the last bullet (one through the bot hits the wall too: same ray).
        if (_phase == Phase.Ready && _d.IsMe(e.Userid) && _shots.Count > 0 && _shots[^1].Impact == null)
            _shots[^1] = _shots[^1] with { Impact = new Vector3(e.X, e.Y, e.Z) };
        return HookResult.Continue;
    }

    HookResult OnHurt(EventPlayerHurt e, GameEventInfo info)
    {
        // Only while this drill plays: every drill plugin is loaded, the others' bots must die.
        if (_phase is Phase.Idle or Phase.Done || !_d.IsBot(e.Userid) || e.Userid is not { } bot) return HookResult.Continue;
        SetHealth(bot, BotHealth);
        if (_phase == Phase.Ready && _d.IsMe(e.Attacker) && _hit.Count > 0 && OnTarget.Contains(e.Hitgroup))
            _hit[^1] = true;
        return HookResult.Continue;
    }

    HookResult OnDeath(EventPlayerDeath e, GameEventInfo info)
    {
        if (_phase is Phase.Ready && e.Userid != null && (_d.IsMe(e.Userid) || _d.IsBot(e.Userid)))
        {
            _shots.Clear();  // a death mid-spray: no score for it
            _hit.Clear();
            Again(skip: false);
        }
        return HookResult.Continue;
    }

    void OnTick()
    {
        if (_phase == Phase.Ready && _shots.Count > 0 && Server.CurrentTime - _lastShot > GapS) EndSpray();
        if (_phase == Phase.Ready) Hold();
    }

    void EndSpray()
    {
        if (_d.Session is not { } session || _tally == null || Current is not { } s) return;
        var n = _shots.Count;
        var shots = _shots.Take(_mag).ToList();
        var hitList = _hit.Take(_mag).ToList();
        _shots.Clear();
        _hit.Clear();
        TopUp();
        if (n < 2) return;  // a tap is not a spray
        if (!_d.Test) _patterns.Learn(s.Weapon, shots);
        var hits = hitList.Count(h => h);
        var clip = Gun()?.Clip1 ?? 0;
        var shortN = Short(shots);
        var result = Sight.Blocked(shortN, shots) ? "blocked" : _moved ? "moved" : n >= _mag ? "spray" : clip > 0 ? "released" : "partial";
        var cone = Patterns.Cone(PerfectU, s.Dist);  // an angle from his eye (idea 1797521996-4); a whole magazine only
        int? within = result == "spray" && Chest() is { } wc ? Patterns.Within(shots, wc, cone) : null;
        var perfect = within == shots.Count;
        var miss = new List<float[]>();
        var advice = Chest() is { } c ? Patterns.Advice(shots, hitList, c, miss) : "";
        Marks.Clear();
        var guide = Guide();
        if (Chest() is { } c2) Patterns.DrawSpray(c2, shots);
        var row = new Dictionary<string, object?>
        {
            ["spot"] = _tally.Current + 1, ["label"] = s.Label, ["result"] = result, ["dist"] = s.Dist, ["weapon"] = s.Weapon,
            ["bullets"] = Math.Min(n, _mag), ["mag"] = _mag, ["hits"] = hits,
            ["tens"] = Enumerable.Range(0, (shots.Count + 9) / 10).Select(b => hitList.Skip(b * 10).Take(10).Count(h => h)).ToList(),
            ["miss"] = miss, ["guide"] = guide, ["speed"] = _scale,
            ["sight"] = _sight, ["nudge"] = _nudge, ["short"] = shortN, ["line"] = MathF.Round(_line), ["held_off"] = _heldOff,
        };
        _heldOff = 0;
        if (within != null) { row["perfect"] = perfect; row["within"] = within; row["cone"] = MathF.Round(cone, 2); }
        if (result == "spray") row["tally"] = _tally.Sprays + 1;  // carried in too
        var first10 = result == "spray" ? Tally.Score(row, hitList, _mag) : 0;
        _d.Row(row);
        _d.Trace($"spray: {result}, {hits}/{n} on target, mag {_mag}");
        var learnt = guide ? "" : $"\nno {s.Weapon[7..]} pattern yet: empty one magazine, then the green path shows";
        _d.Flash((result == "spray" ? $"First 10 bullets: {first10}/10 on him · all {_mag}: {hits}\n" : "") + result switch
        {
            "spray" when perfect && _scale >= 1f => $"PERFECT at full speed: {_mag}/{_mag}\n{advice}",
            "spray" when perfect => $"PERFECT: speed {_scale:0.0#} -> {Math.Min(1f, _scale + SlowStep):0.0#}\n{advice}",
            "spray" => $"{within}/{_mag} within {cone:0.0#}° of the chest at speed {_scale:0.0#}: all {_mag} to go faster\n{advice}{learnt}",
            "released" => $"Released at bullet {n}/{_mag}: hold the whole magazine. Reload (R), again{learnt}",
            "blocked" => BlockedText(shortN, shots.Count),
            "partial" => $"{n} bullets: start with a full magazine. Reload (R) first",
            _ => $"Too close: spray from {_line:0}+ u away, behind the red line (he is {s.Dist:0} u off your spot). F6 = back on it",
        }, ShowS * _scale);
        if (result != "spray") return;
        if (perfect && !_d.Test) SetScale(_patterns.SetSpeed(s.Weapon, Math.Min(1f, _scale + SlowStep)));
        var nextSpot = _tally.Record(first10);
        if (_d.TimeUp() || _tally.Done(session.Laps, Blind))
        {
            Finish(_d.TimeUp() ? "timeup" : "complete");
            return;
        }
        if (!nextSpot) return;
        _phase = Phase.Pause;
        Later(ShowS * _scale);  // time to read it and to look at the red against the green
    }

    void Again(bool skip)
    {
        if (_phase is Phase.Done or Phase.Idle || _tally == null) return;
        if (skip)
        {
            _tally.Skip();
            _heldOff = 0;
        }
        _phase = Phase.Pause;
        Later(0.2f);
    }

    void Finish(string why)
    {
        _phase = Phase.Done;
        Server.ExecuteCommand("bot_stop 1");
        SetScale(1f);
        if (_d.Session is not { } s || _tally == null) return;
        _d.Row(new Dictionary<string, object?> { ["event"] = why, ["sprays"] = _tally.Sprays, ["spots"] = s.Spots.Count });
    }
}
