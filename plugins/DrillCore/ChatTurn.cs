// Which chat line has the HUD's one slot, and when (idea 1798878101-3, review 1798878101: at 66.46 s and
// 178.93 s he was shooting under "Claude: thinking…" instead of the drill's sentence, and lost both reps; the
// replies took about 20 s). Thinking shows only while he has not moved since his chat; an answer is on the HUD
// only between reps: one that arrives during a rep, or that a rep cuts off before ReadS, waits for the next
// pause. No CounterStrikeSharp here (ChatHud.cs drives it).
namespace DrillCore;

public sealed class ChatTurn
{
    public const string Thinking = "Claude: thinking…";
    public const float ThinkS = 90f;  // no answer this long: the drill chat unit is down, stop saying it thinks
    public const float AnswerS = 6f;  // the answer's first characters stay this long
    public const float ReadS = 2f;    // cut off by a rep sooner than this: he has not read it, it comes again

    public string Line { get; private set; } = "";
    public float At { get; private set; } = -1;  // when Line took the slot
    public float Until { get; private set; }
    string? _owed;                               // the answer waiting for a pause

    void Show(string line, float now, float s) => (Line, At, Until) = (line, now, now + s);

    public void Ask(float now)
    {
        _owed = null;
        Show(Thinking, now, ThinkS);
    }

    public void Answer(string line, float now, bool rep)
    {
        if (!rep) { _owed = null; Show(line, now, AnswerS); return; }
        _owed = line;
        if (Line == Thinking) Until = 0;
    }

    /// <summary>Every tick; `held`: he has not moved since his chat. True: the HUD changed, draw it.</summary>
    public bool Tick(float now, bool rep, bool held)
    {
        var changed = false;
        if (now < Until && (Line == Thinking ? !held : rep))
        {
            if (Line != Thinking && now - At < ReadS) _owed = Line;
            Until = 0;
            changed = true;
        }
        if (rep || _owed is not { } answer) return changed;
        _owed = null;
        Show(answer, now, AnswerS);
        return true;
    }
}
