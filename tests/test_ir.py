"""Tests of gothi-ir, no phone needed:  python3 -m unittest discover -s tests   (gothi is taken from ../n900-gothi, or PYTHONPATH)"""
import os
import struct
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "module", "ir"))
for cand in (os.path.join(HERE, "..", "..", "n900-gothi"), "/opt/gothi/lib"):
    if os.path.isdir(os.path.join(cand, "gothi")):
        sys.path.insert(0, cand)
        break

import ir_lib as L  # noqa: E402
import ir_lirc  # noqa: E402
import module as M  # noqa: E402
from gothi import keys  # noqa: E402
from gothi.canvas import Canvas  # noqa: E402
from gothi.dolphin import DolphinState, load_rules  # noqa: E402
from gothi.settings import Settings  # noqa: E402
from gothi.ui import Gothi, Menu  # noqa: E402

SAMPLE = os.path.join(HERE, "..", "samples", "Samsung_TV_basic.ir")


def decode_pwm(t, nbits, one_space, has_stop=True, by="space"):
    """Bits (least significant first) of a frame that has a preamble of two values, then (mark, space) per bit; checks the length.
    A bit is told by the length of its space (NEC, Samsung) or of its mark (Sony)."""
    body = t[2:] if has_stop is False else t[2:-1]
    pairs = [(body[i], body[i + 1]) for i in range(0, len(body) - (0 if has_stop else 1), 2)]
    if not has_stop:
        pairs.append((body[-1], 600))                              # the last space is not sent
    assert len(pairs) == nbits, (len(pairs), nbits)
    return sum((1 if (sp if by == "space" else mk) >= one_space else 0) << i for i, (mk, sp) in enumerate(pairs))


def decode_rc5(durations):
    halves = [0]                                                    # the idle space that is not sent
    level = 1
    for d in durations:
        halves += [level] * round(d / 888)
        level ^= 1
    if len(halves) % 2:
        halves.append(0)
    return [1 if (halves[i], halves[i + 1]) == (0, 1) else 0 for i in range(0, len(halves), 2)]


class ParseTest(unittest.TestCase):
    def test_sample_file_parses(self):
        buttons, errors = L.parse(open(SAMPLE).read())
        self.assertEqual(errors, [])
        self.assertEqual([b.name for b in buttons[:5]], ["Mute", "Vol_up", "Vol_down", "Up", "Down"])
        by = {b.name: b for b in buttons}
        self.assertEqual(len(buttons), 34)
        self.assertEqual((by["Power"].protocol, by["Power"].address, by["Power"].command), ("Samsung32", 7, 2))
        self.assertEqual([by[n].command for n in ("Up", "Down", "Left", "Right", "Ok", "Return")], [0x60, 0x61, 0x65, 0x62, 0x68, 0x58])
        self.assertEqual(len({b.name for b in buttons}), 34)                              # no name twice

    def test_raw_parsed_broken_and_roundtrip(self):
        text = """Filetype: IR signals file
Version: 1
#
name: A
type: raw
frequency: 36000
duty_cycle: 0.250000
data: 100 200 300 400 500 600
#
name: B
type: parsed
protocol: NECext
address: 87 C5 00 00
command: 03 FC 00 00
#
name: Broken
type: parsed
protocol: NEC
#
name: Bad raw
type: raw
data: 10 -5
#
name: Weird
type: magic
"""
        buttons, errors = L.parse(text)
        self.assertEqual([b.name for b in buttons], ["A", "B"])
        self.assertEqual(len(errors), 3)
        self.assertEqual((buttons[1].address, buttons[1].command), (0xC587, 0xFC03))
        again, e2 = L.parse(L.dump(buttons))
        self.assertEqual((e2, [(b.name, b.kind, b.protocol, b.address, b.command, b.frequency, b.data) for b in again]),
                         ([], [(b.name, b.kind, b.protocol, b.address, b.command, b.frequency, b.data) for b in buttons]))
        self.assertEqual(L.parse("")[0], [])                                      # nothing is not an error of the parser
        self.assertEqual(L.hex_le("07 00 00 00"), 7)
        self.assertEqual(L.to_hex_le(0x1234), "34 12 00 00")


class EncodeTest(unittest.TestCase):
    def test_samsung32_frame(self):
        p = L.encode(L.Button("Power", "parsed", "Samsung32", 7, 2))
        self.assertEqual((p.carrier, p.duty, len(p.timings), p.timings[:2], p.timings[-1]), (38000, 33, 67, [4500, 4500], 550))
        self.assertEqual(len(p.timings) % 2, 1)
        v = decode_pwm(p.timings, 32, 1000)
        self.assertEqual([(v >> s) & 0xFF for s in (0, 8, 16, 24)], [0x07, 0x07, 0x02, 0xFD])      # address twice, command, its complement
        self.assertEqual({p.timings[i] for i in range(2, 66, 2)}, {550})

    def test_nec_variants(self):
        p = L.encode(L.Button("x", "parsed", "NEC", 0x04, 0x08))
        v = decode_pwm(p.timings, 32, 1000)
        self.assertEqual([(v >> s) & 0xFF for s in (0, 8, 16, 24)], [0x04, 0xFB, 0x08, 0xF7])
        self.assertEqual((p.timings[:2], len(p.timings)), ([9000, 4500], 67))
        v = decode_pwm(L.encode(L.Button("x", "parsed", "NECext", 0xC587, 0xFC03)).timings, 32, 1000)
        self.assertEqual(v, 0xFC03C587)
        v = decode_pwm(L.encode(L.Button("x", "parsed", "NEC42", 0x1234, 0xA5)).timings, 42, 1000)
        self.assertEqual((v & 0x1FFF, (v >> 13) & 0x1FFF, (v >> 26) & 0xFF, (v >> 34) & 0xFF), (0x1234, ~0x1234 & 0x1FFF, 0xA5, ~0xA5 & 0xFF))
        v = decode_pwm(L.encode(L.Button("x", "parsed", "NEC42ext", 0x2345678, 0xBEEF)).timings, 42, 1000)
        self.assertEqual((v & 0x3FFFFFF, v >> 26), (0x2345678, 0xBEEF))

    def test_sirc_is_three_frames_and_has_no_trailing_space(self):
        for proto, n, alen in (("SIRC", 12, 5), ("SIRC15", 15, 8), ("SIRC20", 20, 13)):
            p = L.encode(L.Button("x", "parsed", proto, 0x11, 0x2A))
            self.assertEqual((p.carrier, p.repeats, p.period, len(p.timings) % 2, p.timings[:2]), (40000, 3, 45000, 1, [2400, 600]))
            v = decode_pwm(p.timings, n, 900, has_stop=False, by="mark")
            self.assertEqual((v & 0x7F, v >> 7), (0x2A, 0x11), proto)
            self.assertLess(sum(p.timings), 45000)

    def test_rc5_frame(self):
        p = L.encode(L.Button("x", "parsed", "RC5", 5, 35))
        self.assertEqual((p.carrier, len(p.timings) % 2), (36000, 1))
        bits = decode_rc5(p.timings)
        self.assertEqual(bits[:3], [1, 1, 0])                                          # two start bits, the toggle bit
        self.assertEqual((int("".join(map(str, bits[3:8])), 2), int("".join(map(str, bits[8:14])), 2)), (5, 35))
        self.assertEqual(len(bits), 14)

    def test_raw_and_unsupported(self):
        p = L.encode(L.Button("r", "raw", None, 0, 0, 36000, 0.25, [100, 200, 300, 400]))
        self.assertEqual((p.carrier, p.duty, p.timings), (36000, 25, [100, 200, 300]))     # the final space is dropped: a mark must be last
        with self.assertRaises(L.Unsupported):
            L.encode(L.Button("r", "raw", None, 0, 0, 38000, 0.33, [10] * 400))
        with self.assertRaises(L.Unsupported):
            L.encode(L.Button("k", "parsed", "Kaseikyo", 1, 2))


class TransmitterTest(unittest.TestCase):
    def tx(self, **kw):
        self.f = tempfile.NamedTemporaryFile(delete=False)
        self.f.close()
        self.calls = []
        self.slept = []

        def fake_ioctl(fd, req, arg):
            if req == ir_lirc.LIRC_GET_FEATURES:
                arg[:] = struct.pack("I", 0x302)                                          # what the real device answers
            self.calls.append((req, bytes(arg)))

        t = ir_lirc.Transmitter(device=self.f.name, loader=None, unloader=None, ioctl=fake_ioctl, sleep=self.slept.append, **kw)
        self.addCleanup(os.unlink, self.f.name)
        return t

    def test_sends_carrier_duty_and_the_timings(self):
        t = self.tx()
        t.send(L.encode(L.Button("p", "parsed", "Samsung32", 7, 2)))
        t.close()
        self.assertEqual([c[0] for c in self.calls[:3]], [ir_lirc.LIRC_GET_FEATURES, ir_lirc.LIRC_SET_SEND_CARRIER, ir_lirc.LIRC_SET_SEND_DUTY_CYCLE])
        self.assertEqual(struct.unpack("I", self.calls[1][1])[0], 38000)
        self.assertEqual(struct.unpack("I", self.calls[2][1])[0], 33)
        data = open(self.f.name, "rb").read()
        self.assertEqual(len(data), 67 * 4)
        self.assertEqual(struct.unpack("3I", data[:12]), (4500, 4500, 550))

    def test_repeats_wait_for_the_period(self):
        t = self.tx()
        t.send(L.encode(L.Button("s", "parsed", "SIRC", 1, 2)))
        self.assertEqual(len(self.slept), 2)                                           # between three frames
        self.assertTrue(all(0 < s < 0.045 for s in self.slept))
        self.assertEqual(os.path.getsize(self.f.name), 3 * 25 * 4)

    def test_errors(self):
        t = ir_lirc.Transmitter(device="/definitely/not/here", loader=None, unloader=None)
        with self.assertRaises(ir_lirc.IrError):
            t.send(L.Plan(38000, 33, [1, 2, 3]))
        t = self.tx()
        with self.assertRaises(ir_lirc.IrError):
            t.send(L.Plan(38000, 33, [1, 2]))                                         # an even number of values
        with self.assertRaises(ir_lirc.IrError):
            t.send(L.Plan(38000, 33, [5] * 301))


class ModuleSceneTest(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = self.t.name

    def tearDown(self):
        self.t.cleanup()

    def put(self, base, rel, text=None):
        p = os.path.join(self.d, base, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(text if text is not None else open(SAMPLE).read())
        return p

    def test_find_remotes_order_depth_and_override(self):
        self.put("pkg", "TV.ir")
        self.put("mine", "Brand/Model.ir")
        mine_tv = self.put("mine", "TV.ir")
        self.put("mine", "a/b/c/d/Too_deep.ir")
        self.put("mine", "notes.txt", "x")
        found = M.find_remotes([os.path.join(self.d, "pkg"), os.path.join(self.d, "mine"), os.path.join(self.d, "missing")])
        self.assertEqual(list(found), ["Brand/Model", "TV"])
        self.assertEqual(found["TV"], mine_tv)                                           # the later folder wins

    def test_no_remotes_says_where_to_put_them(self):
        os.environ["GOTHI_IR"] = os.path.join(self.d, "none")
        try:
            sc = M.create(None)
        finally:
            del os.environ["GOTHI_IR"]
        self.assertTrue(any("MyDocs/gothi/ir" in ln for ln in sc.lines))
        Gothi(sc, Settings(os.devnull)).draw(Canvas())

    def test_remotes_buttons_send_notes_and_deed(self):
        self.put("r", "TV.ir")
        self.put("r", "Broken.ir", "Filetype: IR signals file\n#\nname: X\ntype: parsed\n")
        sent = []

        class Tx:
            def send(self, plan):
                sent.append(plan)
                if len(sent) == 2:
                    raise ir_lirc.IrError("no /dev/lirc0")

            def close(self):
                sent.append("closed")

        remotes = M.find_remotes([os.path.join(self.d, "r")])
        rules = load_rules(user_path=os.devnull, extra=[{"deeds": {"ir_send": {"group": "modules", "xp": 2}}}])
        st = DolphinState(rules, path="", now=1_800_000_000)
        menu = M.Remotes(remotes, Tx())
        g = Gothi(Menu("Modules", [("Infrared", lambda gg: menu)]), Settings(os.devnull), st)
        g.key(keys.OK)                                            # open it from the menu of the modules, as in the app
        g.key(keys.OK)                                            # Broken (the first in the list)
        self.assertEqual(g.top.__class__.__name__, "Message")     # a file without a usable button
        g.key(keys.BACK)
        g.stack[1].sel = 1
        g.key(keys.OK)                                            # TV.ir
        b = g.top
        self.assertIsInstance(b, M.Remote)                        # the page that looks like a remote, not a list
        b.spawn = lambda f: f()
        g.key(keys.OK)                                            # the OK tile
        self.assertEqual(len(sent), 1)
        g.draw(Canvas())
        g.key(keys.UP)                                            # the driver fails
        self.assertEqual(b.note, "no /dev/lirc0")
        g.draw(Canvas())
        g.tick(1_800_000_000)
        self.assertEqual(st.xp, 2)                                # once, for the first send
        g.key(keys.BACK)
        g.key(keys.BACK)
        time.sleep(0.2)
        self.assertIn("closed", sent)                             # leaving the list unloads the driver

    def test_one_tap_sends_with_touch_on(self):
        btn, _ = L.parse(open(SAMPLE).read())
        sent = []

        class Tx:
            def send(self, plan):
                sent.append(plan)
        b = M.Buttons("X", btn, Tx(), spawn=lambda f: f())
        st = Settings(os.devnull)
        st["touch_screen"] = True
        g = Gothi(b, st)
        for kind in ("down", "up"):
            g.touch(kind, 40, 14 + 12)                           # the second row, one tap
        self.assertEqual((len(sent), b.sel, b.note), (1, 1, "sent: Vol up"))

    def test_unsupported_protocol_is_shown_not_raised(self):
        text = "Filetype: IR signals file\n#\nname: K\ntype: parsed\nprotocol: Kaseikyo\naddress: 01 00 00 00\ncommand: 02 00 00 00\n"
        btn, _ = L.parse(text)

        class Tx:
            def send(self, plan):
                raise AssertionError("must not be called")
        b = M.Buttons("X", btn, Tx(), spawn=lambda f: f())
        g = Gothi(b, Settings(os.devnull))
        g.key(keys.OK)
        self.assertTrue(b.note.startswith("Kaseikyo"))


if __name__ == "__main__":
    unittest.main()
