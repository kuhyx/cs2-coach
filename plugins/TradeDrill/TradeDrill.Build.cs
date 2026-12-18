// Which build runs: on each load with a session (and each hot reload) a row {"event": "ready", "build": <id>},
// the id install.sh built it with (-p:DrillBuild, coach.pluginbuild.source_id of its sources; "" for a build
// without one). The coach compares it with its own sources before the first rep: another build is
// "stale_plugin", unverified, and he hears "OLD PLUGIN" (review 1797609176: no row had a "stage", the ladder
// pushed minutes before never ran on the server and nothing said so).
using System.Reflection;

namespace TradeDrill;

public sealed partial class TradeDrill
{
    static readonly string Build = typeof(TradeDrill).Assembly.GetCustomAttributes<AssemblyMetadataAttribute>()
        .FirstOrDefault(a => a.Key == "DrillBuild")?.Value ?? "";

    void ReadyRow() => _d.Row(new() { ["event"] = "ready", ["build"] = Build });
}
