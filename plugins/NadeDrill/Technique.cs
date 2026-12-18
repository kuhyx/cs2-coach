// NadeDrill: new lineups taught by technique in kuhy's own order, standing, crouch, jumpthrow,
// crouch jumpthrow, then right or both click (review 1797595598: standing left-click lineups
// landed 4/8, standing jumpthrows 1/6). coach.nadetech unlocks the next technique once 3 of the
// current one are at "call" and gives each spot served the current one, "technique": "standing
// throws, 1/3 at call"; the HUD's last line says "Technique: standing throws, 1/3 at call" (not
// in the call view: only the call there).
using System.Text.Json.Serialization;

namespace NadeDrill;

public sealed partial class Spot
{
    /// <summary>The technique being taught and how far, "standing throws, 1/3 at call"; null: all unlocked.</summary>
    [JsonPropertyName("technique")] public string? Technique { get; set; }
}

public sealed partial class NadeDrill
{
    /// <summary>"\nTechnique: standing throws, 1/3 at call", else "".</summary>
    string TechLine(Spot s) => _view == "call" || string.IsNullOrEmpty(s.Technique) ? "" : "\nTechnique: " + s.Technique;
}
