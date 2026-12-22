// The self-test's pace (tools/peekserver/e2e.py --drill trade; as NadeDrill/TestSpeed.cs): its 17 reps took 137 s of
// play, most of it waits no check reads. In the self-test only: the pause after a result is TestPauseS, not 2.5 s
// (the staged late kill drops TestLateS into it, Test.cs; the cue's TRADE! replaces a result still up, OneSentence);
// a rep's cue is drawn in 1-TestCueMaxS s, inside the 1-2.5 s its check asks; a staged miss (the bots stay stopped,
// no fight) ends TestMissS after its cue, not at the trade window, its row's trade_s still the window. His own
// sessions keep the 2.5 s pause, the 1-2.5 s cue and the window. Game speed is unchanged. The test's bots go
// TestDelayS after they are added, not DrillCore's 4 s (StartRep tries again 0.5 s on while none plays him yet).
namespace TradeDrill;

public sealed partial class TradeDrill
{
    const float TestPauseS = 0.6f, TestCueMaxS = 1.2f, TestMissS = 1f, TestDelayS = 2f;

    float PauseS => _d.Test ? TestPauseS : 2.5f;  // between reps: the result stays on screen

    float CueMax => _d.Test ? TestCueMaxS : CueMaxS;

    /// <summary>Live this long after the cue, then missed.</summary>
    float LiveS(Session ses) => _d.Test && _testMiss ? TestMissS : Window(ses);
}
