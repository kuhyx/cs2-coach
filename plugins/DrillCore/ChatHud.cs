// His chat to Claude on the HUD (review 1797757861: he typed "test", the answer went to chat, which
// fades during reps, and he spent the next reps in the menu waiting for it). The HUD budget (kuhy,
// 2026-12-18: one instruction line, one result line) holds: these only follow a chat he typed.
//  - The result line (the flash's slot, Hud.cs) is borrowed: "Claude: thinking…" from the ack until
//    he moves or the answer is printed, then "Claude: <its start, one line of 40>" for 6 s between reps
//    (ChatTurn.cs, ChatWords.cs). A rep's result flashed after it takes the slot back; the newer one wins.
//  - The next rep waits: a drill's rep start asks ChatHeld(start) first, and once he chatted it is
//    held until a movement key (W/A/S/D), then started. Meanwhile the instruction line says so.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace DrillCore;

public sealed partial class Drill<TSession>
{
    const int AnswerChars = 110;   // that many of them, in lines of at most:
    const int HudLine = 60, BigLine = 40;   // the center text's; the big text's (ScreenText: 1.5-2 degrees a letter)
    const PlayerButtons Moves = PlayerButtons.Forward | PlayerButtons.Back | PlayerButtons.Moveleft | PlayerButtons.Moveright;
    public const string ChatWait = "Chat sent: move (W/A/S/D) to go on";

    readonly ChatTurn _chat = new();
    float _flashAt = -1;
    bool _chatHold;
    Action? _chatStart;

    /// <summary>True while a rep runs: an answer then stays off the HUD till the next pause (ChatTurn.cs).</summary>
    public Func<bool> InRep { get; init; } = () => false;

    bool ChatRep() => !_chatHold && InRep();  // not moved since his chat: he is reading, no rep

    /// <summary>A rep start's first question: true while he hasn't moved since his chat; `start`
    /// then runs once he does.</summary>
    public bool ChatHeld(Action start)
    {
        if (!_chatHold) return false;
        if (_chatStart == null) Trace("chat: the next rep waits for a movement key");
        _chatStart = start;
        return true;
    }

    /// <summary>The ack went out: thinking, and the next rep waits.</summary>
    void Asked()
    {
        _chat.Ask(Server.CurrentTime);
        _chatHold = true;
    }

    /// <summary>An answer printed in his chat: its start on the HUD for a while.</summary>
    void Answered(string text)
    {
        const string who = "Claude: ";
        var line = OneSentence ? who + ChatWords.Short(text, BigLine - who.Length)   // the whole answer is in his chat
            : string.Join("\n", Wrap(who + Clip(text, AnswerChars), BigHud ? BigLine : HudLine));
        Trace($"chat on the HUD: {line}");
        _chat.Answer(line, Server.CurrentTime, ChatRep());
    }

    /// <summary>`text` cut to at most `n` characters at a space, "…" when cut.</summary>
    public static string Clip(string text, int n)
    {
        text = text.Trim();
        if (text.Length <= n) return text;
        var cut = text[..n];
        var sp = cut.LastIndexOf(' ');
        return (sp > n / 2 ? cut[..sp] : cut).TrimEnd() + "…";
    }

    /// <summary>The HUD: the chat line in the result line's slot, the wait in the instruction's.</summary>
    string WithChat(string body, string flash)
    {
        var now = Server.CurrentTime;
        if (_chatHold && _chatStart != null) body = ChatWait;
        var chat = now < _chat.Until && !(flash != "" && _flashAt >= _chat.At) ? _chat.Line : flash;
        // one sentence: the chat line replaces the body, but a held rep's "move to go on" beats "thinking…"
        if (OneSentence && chat != "") return chat == ChatTurn.Thinking && _chatHold && _chatStart != null ? body : chat;
        return chat == "" ? body : body == "" ? chat : chat + "\n" + body;
    }

    void ChatTick()
    {
        ChatMove();
        if (_chat.Tick(Server.CurrentTime, ChatRep(), _chatHold)) Draw();
    }

    /// <summary>While held: a movement key ends the hold and starts the waiting rep.</summary>
    void ChatMove()
    {
        if (!_chatHold || Me() is not { } me) return;
        var keys = me.Pawn.Value?.MovementServices is { } m ? (PlayerButtons)m.Buttons.ButtonStates[0] : 0;
        if ((keys & Moves) == 0) return;
        _chatHold = false;
        if (_chatStart is not { } start) return;
        _chatStart = null;
        Trace("chat: moved, the rep starts");
        AddTimer(0.2f, start);
    }
}
