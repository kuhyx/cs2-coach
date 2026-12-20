// XhairReplay: an AWP or Scout rep starts scoped (session review 1797606364: 24 AWP reps, 1 kill;
// on spot 6, 14 height fails with 0 shots; spot 25 went 0 for 12; in f03 he fires the AWP unscoped,
// with no crosshair on screen: the plugin judged a crosshair he could not see). When the draw ends
// (Drawing), still frozen, zoom level 1 is forced on his gun (ScopeIn), so he holds the angle as in
// the match. Height is judged only while he is scoped (Judge.cs asks Scoped). A shot while he is
// unscoped (no scoped tick within ScopeGapS before it) ends the rep as "noscope", a loss for the
// spot, told "scope first: no crosshair unscoped" in the note line a result's note already uses.
// The row says "scoped": null on a gun with no scope, else whether the rep's shots (and its end)
// were scoped (false only on "noscope").
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace XhairReplay;

public sealed partial class XhairReplay
{
    const float ScopeGapS = 0.1f;   // a shot this long after his last scoped tick was fired unscoped
    public const string NoScopeNote = "scope first: no crosshair unscoped";

    bool _sniper, _scopeForced;     // this rep's gun has a scope; zoom level 1 was forced at its start
    float _lastScoped;              // the last tick he was scoped

    /// <summary>The guns judged scoped: an AWP or a Scout (Aim.Band's sniper bands are theirs too).</summary>
    public static bool IsSniper(string weapon) => weapon is "weapon_awp" or "weapon_ssg08";

    /// <summary>A rep's start: a sniper's gun is zoomed to level 1 (already zoomed: left as it is).</summary>
    void ScopeIn(CCSPlayerController me, Spot s)
    {
        _sniper = IsSniper(s.Me.Weapon);
        _scopeForced = false;
        _lastScoped = Server.CurrentTime;
        if (!_sniper || me.PlayerPawn.Value is not { } pawn
            || pawn.WeaponServices?.ActiveWeapon.Value?.As<CCSWeaponBaseGun>() is not { } gun) return;
        if (gun.ZoomLevel == 0)
        {
            gun.ZoomLevel = 1;
            Utilities.SetStateChanged(gun, "CCSWeaponBaseGun", "m_zoomLevel");
        }
        pawn.IsScoped = true;
        Utilities.SetStateChanged(pawn, "CCSPlayerPawn", "m_bIsScoped");
        _scopeForced = true;
        _d.Trace($"{s.Me.Weapon}: scoped in, zoom level 1");
    }

    /// <summary>He is looking through the scope: his pawn says scoped or his gun is zoomed.</summary>
    static bool IsScoped(CCSPlayerController me) =>
        me.PlayerPawn.Value is { } p && (p.IsScoped || p.WeaponServices?.ActiveWeapon.Value?.As<CCSWeaponBaseGun>() is { ZoomLevel: > 0 });

    /// <summary>Each tick of a rep: when he was last scoped. A test lap's bot is not asked to scope.</summary>
    void ScopeTick(CCSPlayerController me)
    {
        if (!_sniper) return;
        if (_d.Test || IsScoped(me)) _lastScoped = Server.CurrentTime;
    }

    /// <summary>Height is judged only while he is scoped (a gun with no scope: always).</summary>
    bool Scoped() => !_sniper || Server.CurrentTime - _lastScoped <= ScopeGapS;

    /// <summary>His shot: fired unscoped with a sniper rifle ends the rep as "noscope".</summary>
    bool NoScope()
    {
        if (!_sniper || Scoped()) return false;
        _note = NoScopeNote;
        _d.Trace($"a shot unscoped, {Server.CurrentTime - _lastScoped:0.00}s after his last scoped tick");
        return true;
    }

    /// <summary>The row's "scoped": null with no scope on the gun, false on a "noscope".</summary>
    IEnumerable<KeyValuePair<string, object?>> ScopeRow(string result)
    {
        yield return new("scoped", _sniper ? result != "noscope" : null);
        if (_sniper) yield return new("scope_forced", _scopeForced);
    }
}
