"""The self-test's staged slow win (coach.peekfollow.SLOW), a row for test_peektest's laps."""
from coach import peekfollow


def slow(rep, lap=2, **kw):
    """A pistol head hit the bot lived, won with the next shot 0.62 s later: not counted."""
    return rep(1, peekfollow.SLOW, lap, True, counted=False, bot_hp_after=30, followup_s=0.62, test_follow=True, test_slow=True, **kw)
