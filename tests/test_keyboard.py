from humanoid_twin.keyboard import CTRL, PRESS, RELEASE, REPEAT, SHIFT, Key, Motion, motion, parse


def test_parse_letters_arrows_and_modifiers():
    data = b"\x1b[120u\x1b[120;1:2u\x1b[120;1:3u\x1b[A\x1b[1;2:3A\x1b[57441;2u\x1b[99;5u\x1b[27u"
    assert parse(data) == [
        Key("x", 0, PRESS),
        Key("x", 0, REPEAT),
        Key("x", 0, RELEASE),
        Key("up", 0, PRESS),
        Key("up", SHIFT, RELEASE),
        Key("shift", SHIFT, PRESS),
        Key("c", CTRL, PRESS),
        Key("escape", 0, PRESS),
    ]


def test_parse_ignores_other_bytes():
    assert parse(b"x\x1b[?11u") == []


def test_motion_follows_held_keys():
    assert motion(set()) == Motion()
    assert motion({"up"}) == Motion(forward=0.5)
    assert motion({"up", "shift", "left"}) == Motion(forward=1.0, left=1.0)
    assert motion({"up", "down", "e"}) == Motion(turn=-1.0)
