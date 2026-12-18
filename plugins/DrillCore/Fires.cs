// Where a molotov's fire starts, read from the "inferno" entity it makes, not from the
// inferno_startburn event: reading that event's x/y/z (CounterStrikeSharp's GetEventFloat)
// crashed the server once mid-drill (a bad event pointer, SEGV in counterstrikesharp.so,
// the UtilityDrill self-test, 2026-12-17 15:59; kuhy 2026-12-18: "fix it please, if needed
// let's create our own solution"). The inferno is made where the molotov burst, so its
// origin is the event's x/y/z.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace DrillCore;

public static class Fires
{
    /// <summary>From an OnEntitySpawned listener: when `ent` is a fire, `burst` gets its
    /// origin on the next frame (its index is looked up again, so a fire already gone is skipped).</summary>
    public static void OnSpawned(CEntityInstance ent, Action<float, float, float> burst)
    {
        if (ent.DesignerName != "inferno") return;
        var index = ent.Index;
        Server.NextFrame(() =>
        {
            if (Utilities.GetEntityFromIndex<CBaseEntity>((int)index) is not { IsValid: true } fire
                || fire.DesignerName != "inferno" || fire.AbsOrigin is not { } o) return;
            burst(o.X, o.Y, o.Z);
        });
    }
}
