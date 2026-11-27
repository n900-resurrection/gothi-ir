"""Tests of the remote page (slots, keys of the phone, touch, hold and repeat, Power guard, drawing):  python3 -m unittest discover -s tests"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "module", "ir"))
for cand in (os.path.join(HERE, "..", "..", "n900-gothi"), "/opt/gothi/lib"):
    if os.path.isdir(os.path.join(cand, "gothi")):
        sys.path.insert(0, cand)
        break

import ir_lib as L  # noqa: E402
import ir_lirc  # noqa: E402
import remote as R  # noqa: E402
import slots as S  # noqa: E402
from gothi import keys  # noqa: E402
from gothi.canvas import Canvas  # noqa: E402
from gothi.dolphin import DolphinState, load_rules  # noqa: E402
from gothi.settings import Settings  # noqa: E402
from gothi.ui import Gothi  # noqa: E402

SAMPLE = os.path.join(HERE, "..", "samples", "Samsung_TV_basic.ir")


def buttons():
    return L.parse(open(SAMPLE).read())[0]


class SlotsTest(unittest.TestCase):
    def test_the_sample_fills_every_slot_but_last(self):
        s, rest = S.assign(buttons())
        self.assertEqual(sorted(set(S.SLOTS) - set(s)), ["LAST"])
        self.assertEqual([b.name for b in rest], ["Exit", "Info", "Tools", "Guide"])
        self.assertEqual({k: s[k].name for k in ("PWR", "SRC", "OK", "BACK", "HOME", "MENU", "V+", "V-", "C+", "C-", "MUTE", "0", "9", "PLAY", "PAUSE", "REW", "FWD")},
                         {"PWR": "Power", "SRC": "Source", "OK": "Ok", "BACK": "Return", "HOME": "Home", "MENU": "Menu", "V+": "Vol_up", "V-": "Vol_down",
                          "C+": "Ch_up", "C-": "Ch_down", "MUTE": "Mute", "0": "Num_0", "9": "Num_9", "PLAY": "Play", "PAUSE": "Pause", "REW": "Rewind",
                          "FWD": "Forward"})

    def test_names_of_other_brands(self):
        names = ["POWER", "Vol+", "Vol -", "Channel Up", "CH-", "Enter", "Smart-Hub", "Prev_Ch", "Digit_5", "5x"]
        bs = [L.Button(n, "parsed", "NEC", 1, i) for i, n in enumerate(names)]
        s, rest = S.assign(bs)
        self.assertEqual((s["PWR"].name, s["V+"].name, s["V-"].name, s["C+"].name, s["C-"].name, s["OK"].name), ("POWER", "Vol+", "Vol -", "Channel Up", "CH-", "Enter"))
        self.assertEqual((s["HOME"].name, s["LAST"].name, s["5"].name), ("Smart-Hub", "Prev_Ch", "Digit_5"))
        self.assertEqual([b.name for b in rest], ["5x"])

    def test_the_first_name_of_the_list_wins_and_a_button_is_used_once(self):
        bs = [L.Button(n, "parsed", "NEC", 1, i) for i, n in enumerate(["Exit", "Back", "Return"])]
        s, rest = S.assign(bs)
        self.assertEqual(s["BACK"].name, "Return")
        self.assertEqual(sorted(b.name for b in rest), ["Back", "Exit"])

    def test_sidecar_forces_a_slot_by_exact_name(self):
        bs = buttons()
        s, rest = S.assign(bs, {"PWR": "Guide", "NOPE": "Exit", "HOME": "Missing"})
        self.assertEqual((s["PWR"].name, s["HOME"].name), ("Guide", "Home"))
        self.assertNotIn("Guide", [b.name for b in rest])
        with tempfile.TemporaryDirectory() as d:
            ir = os.path.join(d, "TV.ir")
            with open(ir, "w") as f:
                f.write("x")
            self.assertEqual(S.load_forced(ir), {})
            with open(os.path.join(d, "TV.layout.json"), "w") as f:
                f.write(json.dumps({"PWR": "Guide", "x": 3}))
            self.assertEqual(S.load_forced(ir), {"PWR": "Guide"})
            with open(os.path.join(d, "TV.layout.json"), "w") as f:
                f.write("{broken")
            self.assertEqual(S.load_forced(ir), {})

    def test_key_table_can_be_changed_by_the_user(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "k.json")
            self.assertEqual(S.load_keys(p), S.KEYS)
            with open(p, "w") as f:
                f.write(json.dumps({"x": "Guide", "m": None, "ab": "OK", "q": 5}))
            t = S.load_keys(p)
            self.assertEqual((t["x"], "m" in t, "ab" in t, "q" in t), ("Guide", False, False, False))
            self.assertEqual(t["+"], "V+")

    def test_target_button_by_slot_or_name(self):
        bs = buttons()
        s, _ = S.assign(bs)
        self.assertEqual(S.target_button("V+", s, bs).name, "Vol_up")
        self.assertEqual(S.target_button("info", s, bs).name, "Info")
        self.assertEqual(S.target_button("Smart_Hub", s, bs), None)


class HoldTest(unittest.TestCase):
    def test_nec_holds_with_the_short_burst(self):
        b = L.Button("Up", "parsed", "NEC", 4, 2)
        p = L.hold_plan(b)
        self.assertEqual((p.carrier, p.timings), (38000, [9000, 2250, 560]))
        self.assertEqual(L.hold_period(b), 0.108)

    def test_the_others_send_the_frame_again(self):
        sam = L.Button("Up", "parsed", "Samsung32", 7, 0x60)
        self.assertEqual(L.hold_plan(sam).timings, L.encode(sam).timings)
        sirc = L.Button("Up", "parsed", "SIRC", 1, 2)
        self.assertEqual((L.hold_plan(sirc).repeats, L.encode(sirc).repeats), (1, 3))
        self.assertEqual(L.hold_period(sirc), 0.045)
        raw = L.Button("R", "raw", data=[500, 500, 500])
        self.assertEqual(L.hold_plan(raw).timings, [500, 500, 500])

    def test_rc5_toggle_bit(self):
        rc5 = L.Button("Vol", "parsed", "RC5", 5, 16)
        a, b = L.encode(rc5, 0).timings, L.encode(rc5, 1).timings
        self.assertNotEqual(a, b)
        self.assertEqual(L.encode(rc5).timings, a)                              # the default is what it was before


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class Tx:
    def __init__(self):
        self.plans = []
        self.fail = None

    def send(self, plan):
        if self.fail:
            raise self.fail
        self.plans.append(plan)

    def close(self):
        pass


def make(touch=True, mode="keyboard", h=64, **kw):
    clock, tx = Clock(), Tx()
    rem = R.Remote("Samsung TV", buttons(), tx, spawn=lambda f: f(), clock=clock, keymap=dict(S.KEYS), **kw)
    st = Settings(os.devnull)
    st["touch_screen"] = touch
    st.data["screen"] = "tall" if h == 80 else "classic"
    g = Gothi(rem, st, DolphinState(load_rules(user_path=os.devnull, extra=[{"deeds": {"ir_send": {"group": "modules", "xp": 2}}}]), path="", now=1_800_000_000))
    g.mode, g.h = mode, h
    rem.text_input = mode == "keyboard"                     # what tick() sets: the keyboard is out
    return rem, g, tx, clock


def timings(tx):
    return [p.timings for p in tx.plans]


def frame(name):
    b = next(x for x in buttons() if x.name == name)
    return L.encode(b).timings


def tap(g, x, y):
    g.touch("down", x, y)
    g.touch("up", x, y)


class KeyboardTest(unittest.TestCase):
    def test_dpad_enter_and_digits_send_the_buttons(self):
        rem, g, tx, clock = make()
        g.key(keys.UP)
        g.key(keys.OK)
        g.text("5")
        self.assertEqual(timings(tx), [frame("Up"), frame("Ok"), frame("Num_5")])

    def test_letters_and_signs(self):
        rem, g, tx, clock = make()
        for ch, name in (("+", "Vol_up"), ("-", "Vol_down"), ("m", "Mute"), ("c", "Ch_up"), ("v", "Ch_down"), ("h", "Home"), ("s", "Source"), ("i", "Info"), ("\b", "Return")):
            tx.plans.clear()
            g.text(ch)
            self.assertEqual(timings(tx), [frame(name)], ch)

    def test_a_key_the_remote_does_not_have_says_so(self):
        rem, g, tx, clock = make()
        g.text("l")                                                              # Last: the sample has none
        self.assertEqual((tx.plans, rem.note), ([], "no last"))
        g.text("%")
        self.assertEqual(tx.plans, [])

    def test_held_arrow_repeats_at_the_pace_of_the_protocol(self):
        rem, g, tx, clock = make()
        g.key(keys.RIGHT)                                                        # the first press: the whole frame
        for _ in range(6):                                                       # the keyboard repeats every 30 ms
            clock.t += 0.03
            g.key_repeat = True
            g.key(keys.RIGHT)
        g.key_repeat = False
        self.assertEqual(timings(tx)[0], frame("Right"))
        self.assertEqual(len(tx.plans), 3)                                       # 0 ms, 108 ms (the 4th repeat), 216 ms is later: 180 ms has 1 more at most
        clock.t += 0.2
        g.key_repeat = True
        g.key(keys.RIGHT)
        self.assertEqual(len(tx.plans), 4)

    def test_holding_ok_or_mute_does_not_press_again(self):
        rem, g, tx, clock = make()
        g.key(keys.OK)
        g.text("m")
        for _ in range(5):
            clock.t += 0.5
            g.key_repeat = True
            g.key(keys.OK)
            g.text("m")
        self.assertEqual(len(tx.plans), 2)

    def test_power_needs_two_presses(self):
        rem, g, tx, clock = make()
        g.text("p")
        self.assertEqual((tx.plans, rem.note), ([], "press P again: power"))
        clock.t += 1
        g.text("p")
        self.assertEqual(timings(tx), [frame("Power")])
        g.text("p")                                                              # armed once: a third press asks again
        self.assertEqual(len(tx.plans), 1)
        clock.t += 10
        g.text("p")
        g.text("p")
        self.assertEqual(len(tx.plans), 2)

    def test_power_asks_again_when_the_second_press_is_late(self):
        rem, g, tx, clock = make()
        g.text("p")
        clock.t += R.POWER_ARMED + 1
        g.text("p")
        self.assertEqual(tx.plans, [])

    def test_esc_leaves_and_the_number_page_goes_back_first(self):
        rem, g, tx, clock = make()
        g.stack.insert(0, object.__new__(R.Scene))                               # something below to return to
        g.text("n")
        self.assertEqual(rem.page, "123")
        g.key(keys.BACK)
        self.assertEqual((rem.page, g.top), ("main", rem))
        g.key(keys.BACK)
        self.assertIsNot(g.top, rem)

    def test_text_input_only_with_the_keyboard_out(self):
        rem, g, tx, clock = make(mode="keyboard")
        g.tick(clock())
        self.assertTrue(rem.text_input)
        g.mode = "touch"
        g.tick(clock())
        self.assertFalse(rem.text_input)

    def test_the_deed_is_reported_once(self):
        rem, g, tx, clock = make()
        g.key(keys.OK)
        g.tick(clock())
        g.key(keys.OK)
        g.tick(clock())
        self.assertEqual(g.dolphin.xp, 2)

    def test_errors_become_a_note(self):
        rem, g, tx, clock = make()
        tx.fail = ir_lirc.IrError("no /dev/lirc0")
        g.key(keys.OK)
        self.assertEqual(rem.note, "no /dev/lirc0")
        tx.fail = L.Unsupported("Kaseikyo: not supp")
        g.key(keys.UP)
        self.assertTrue(rem.note.startswith("Kaseikyo"))


class TouchTest(unittest.TestCase):
    def tile(self, rem, action, h=64):
        return next(t for t in rem.tiles(h) if t.action == action)

    def centre(self, rem, action, h=64):
        t = self.tile(rem, action, h)
        return t.x + t.w // 2, t.y + t.h // 2

    def test_a_tap_on_a_tile_sends_once_at_the_touch_down(self):
        rem, g, tx, clock = make()
        tap(g, *self.centre(rem, "OK"))
        tap(g, *self.centre(rem, "HOME"))
        self.assertEqual(timings(tx), [frame("Ok"), frame("Home")])

    def test_the_layout_has_the_same_tiles_in_both_heights_and_they_fit(self):
        for h in (64, 80):
            rem, g, tx, clock = make(h=h)
            for page in ("main", "123"):
                rem.page = page
                for t in rem.tiles(h):
                    self.assertTrue(t.x >= 0 and t.y >= 0 and t.x + t.w <= 128 and t.y + t.h <= h, (h, page, t.action, t.x, t.y, t.w, t.h))
                actions = [t.action for t in rem.tiles(h)]
                self.assertEqual(len(actions), len(set(actions)))
        rem, g, tx, clock = make(h=80)
        self.assertIn("PLAY", [t.action for t in rem.tiles(80)])
        self.assertNotIn("PLAY", [t.action for t in rem.tiles(64)])

    def test_tiles_do_not_overlap(self):
        for h in (64, 80):
            for page in ("main", "123"):
                rem, g, tx, clock = make(h=h)
                rem.page = page
                ts = rem.tiles(h)
                for i, a in enumerate(ts):
                    for b in ts[i + 1:]:
                        self.assertFalse(a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h, (a.action, b.action))

    def test_the_gap_between_tiles_goes_to_the_nearest_tile(self):
        rem, g, tx, clock = make()
        t = self.tile(rem, "UP")
        tap(g, t.x + 3, t.y + t.h)                                               # the one pixel gap below the up arrow is Up's, the row below is Left/OK
        self.assertEqual(len(tx.plans), 1)

    def test_a_finger_held_on_the_volume_repeats(self):
        rem, g, tx, clock = make()
        g.touch("down", *self.centre(rem, "V+"))
        self.assertEqual(timings(tx), [frame("Vol_up")])
        for _ in range(30):                                                      # 30 frames of 33 ms: one second
            clock.t += 0.033
            g.tick(clock.t)
        n = len(tx.plans)
        self.assertGreaterEqual(n, 5)                                            # the first, then about every 108 ms after 400 ms
        self.assertLessEqual(n, 8)
        g.touch("up", *self.centre(rem, "V+"))
        for _ in range(30):
            clock.t += 0.033
            g.tick(clock.t)
        self.assertEqual(len(tx.plans), n)                                       # a lifted finger stops it

    def test_a_held_ok_or_home_does_not_repeat(self):
        rem, g, tx, clock = make()
        for action in ("OK", "HOME", "BACK"):
            g.touch("down", *self.centre(rem, action))
            for _ in range(40):
                clock.t += 0.033
                g.tick(clock.t)
            g.touch("up", 0, 0)
        self.assertEqual(len(tx.plans), 3)

    def test_power_needs_a_long_press(self):
        rem, g, tx, clock = make()
        tap(g, *self.centre(rem, "PWR"))
        self.assertEqual((tx.plans, rem.note), ([], "hold to power"))
        g.touch("down", *self.centre(rem, "PWR"))
        for _ in range(10):
            clock.t += 0.033
            g.tick(clock.t)
            g.draw(Canvas())                                                     # the tile fills up
        self.assertEqual(tx.plans, [])
        for _ in range(15):
            clock.t += 0.033
            g.tick(clock.t)
        self.assertEqual(timings(tx), [frame("Power")])
        for _ in range(30):
            clock.t += 0.033
            g.tick(clock.t)
        g.touch("up", 0, 0)
        self.assertEqual(len(tx.plans), 1)                                       # one send per long press

    def test_the_title_row_is_not_back_here(self):
        rem, g, tx, clock = make()
        g.stack.insert(0, object.__new__(R.Scene))
        tap(g, 10, 3)                                                            # the Power tile, not the title bar
        self.assertIs(g.top, rem)

    def test_touch_off_ignores_the_screen(self):
        rem, g, tx, clock = make(touch=False)
        tap(g, *self.centre(rem, "OK"))
        self.assertEqual(tx.plans, [])

    def test_the_mute_label_between_the_rocker_keys_is_a_key(self):
        rem, g, tx, clock = make()
        tap(g, *self.centre(rem, "MUTE"))
        self.assertEqual(timings(tx), [frame("Mute")])

    def test_number_page_and_more(self):
        rem, g, tx, clock = make()
        tap(g, *self.centre(rem, "page:123"))
        self.assertEqual(rem.page, "123")
        tap(g, *self.centre(rem, "7", 64))
        self.assertEqual(timings(tx), [frame("Num_7")])
        tap(g, *self.centre(rem, "page:more", 64))
        self.assertEqual(g.top.__class__.__name__, "Buttons")
        self.assertEqual([i[0] for i in g.top.items], ["Exit", "Info", "Tools", "Guide"])
        g.key(keys.BACK)
        self.assertIs(g.top, rem)

    def test_play_and_pause_alternate_when_both_exist(self):
        rem, g, tx, clock = make(h=80)
        for _ in range(3):
            tap(g, *self.centre(rem, "PLAY", 80))
        self.assertEqual(timings(tx), [frame("Play"), frame("Pause"), frame("Play")])


class DrawTest(unittest.TestCase):
    def test_draws_in_both_heights_and_pages(self):
        for h in (64, 80):
            for page in ("main", "123"):
                rem, g, tx, clock = make(h=h)
                rem.page = page
                c = Canvas()
                c.h = h
                c.px = bytearray(c.w * h)
                g.draw(c)
                self.assertGreater(sum(c.px), 300, (h, page))

    def test_a_pressed_tile_is_inverted_and_a_missing_button_is_dotted(self):
        rem, g, tx, clock = make()
        c = Canvas()
        g.draw(c)
        plain = bytes(c.px)
        g.key(keys.OK)
        g.draw(c)
        self.assertNotEqual(bytes(c.px), plain)
        clock.t += 1
        g.draw(c)
        self.assertEqual(bytes(c.px), plain)                                     # the flash ends
        s, rest = S.assign([b for b in buttons() if b.name != "Home"])
        bare = R.Remote("X", [b for b in buttons() if b.name != "Home"], tx, clock=clock)
        self.assertFalse(bare._enabled("HOME"))
        self.assertTrue(bare._enabled("UP"))

    def test_a_long_name_and_a_note_fit_between_the_corner_tiles(self):
        rem, g, tx, clock = make()
        rem.name = "A very long name of a remote that does not fit"
        g.draw(Canvas())
        rem.say("something went wrong with the driver")
        g.draw(Canvas())
        self.assertEqual(len(rem.note), 22)


if __name__ == "__main__":
    unittest.main()
