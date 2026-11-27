# Design: the remote page of gothi-ir

Status: **implemented** in gothi-ir 0.2.0 (n900-gothi#15; it needs gothi 0.13). The pictures are screenshots of the page, made on a computer with the sample remote.

The problem: a remote of 34 buttons is a list that scrolls, which is the opposite of a remote control. A real remote has a power key on top, a ring of arrows with OK, a row Back / Home / Menu, two rockers (volume, channel) and number keys, and you press it without looking.

## The page

| classic screen (128 x 64) | a key pressed (volume up) |
|---|---|
| ![Remote page](../screenshots/remote-main.png) | ![Pressed](../screenshots/remote-pressed.png) |

| tall screen (128 x 80): a second row of media keys | the number page (a dotted tile: this remote has no such button) |
|---|---|
| ![Tall](../screenshots/remote-main-tall.png) | ![Numbers](../screenshots/remote-numbers.png) |

- No title bar: the name of the remote sits between Power and Source, every pixel is for the keys.
- A key is a tile of at least 24 x 10 canvas pixels, about 14 x 6 mm on the display of the N900 (one canvas pixel is about 0.57 mm); the arrows are 24 x 14 (14 x 8 mm). The wide tiles are comfortable, the rows of 10 or 11 pixels (6 mm) at the top and the bottom are on the small side; the tall screen makes them 1 pixel taller, and a larger touch area than the drawn tile (the gap between tiles counts for the nearest one) is cheap to add.
- The rockers (VOL, CH) are one pill with + above and - below, like on a real remote.
- A key that was sent flashes inverted for a moment (the infrared light cannot be seen, so the screen is the feedback). The tile itself is the note (the old version wrote it on the title line); a failed send (the driver is busy, a protocol that is not known) flashes the tile twice.
- Keys that the `.ir` file does not have are drawn dimmed (a dotted frame) and do nothing; a tile is never left out, so the layout stays the same on every remote and the fingers learn it.

## Two ways to press

**Keyboard slid out: the phone is the remote.** There is no cursor; a key of the phone is a key of the remote, and the tile shows what was sent.

| key of the phone | sends |
|---|---|
| Up, Down, Left, Right (the d-pad) | the arrows (held: repeat) |
| Enter | OK |
| Backspace | Back / Return |
| Esc, Ctrl | leave the page (the number page goes back to the main one first) |
| digits (Fn + the top row) | Num_0 to Num_9 |
| `+` `-` / volume keys of the phone, if they reach SDL | Vol_up, Vol_down (held: repeat) |
| `m` | Mute |
| `p` | Power (asks first) |
| `c` / `v` | Ch_up / Ch_down |
| `h`, `s`, `i` | Home, Source, Info |

The table is a small file of the module (`keys.json`) that the user can change. Which keys really reach SDL on the N900 (the volume keys, Fn combinations) has to be checked on the phone.

**Touch (Settings > Tap the screen; with the keyboard closed, the cross and the Back button of the touch layout work as the arrows, OK and leave):** the tiles are the buttons. A touch sends at once (not when the finger lifts). A finger that stays down on a rocker or an arrow **repeats** (the repeat frame of the protocol), so the volume moves smoothly. The tile `123` opens the number page; Esc or the Back button returns. The tile `MORE` on the number page opens the list. Power needs a **long press** (the tile fills up while the finger stays down) so a slip does not switch the screen off.

## Which button goes to which tile (slots)

The tiles are fixed slots. The buttons of a `.ir` file are assigned to them **by name**, because the names repeat across the files of the Flipper collections:

| slot | names that fit (case does not matter, `_` and `-` are the same, first match wins) |
|---|---|
| PWR | Power, Power_toggle, Pwr, On_off |
| SRC | Source, Input, Input_select, TV_AV |
| UP / DOWN / LEFT / RIGHT | Up, Down, Left, Right (also Arrow_up, Cursor_up, ...) |
| OK | Ok, Enter, Select |
| BACK | Return, Back, Exit |
| HOME | Home, Smart_hub, Menu_home |
| MENU | Menu, Tools, Settings, Options |
| VOL + / - | Vol_up, Volume_up, Vol+ / Vol_down, Volume_down, Vol- |
| MUTE | Mute (the word **VOL** between the + and - of the volume rocker is its tile, and the key `m`) |
| CH + / - | Ch_up, Channel_up, Ch+ / Ch_down, Channel_down, Ch- |
| 0 to 9 | Num_0 to Num_9, 0 to 9, Digit_0 ... |
| LAST | Last, Prev_ch, Recall (the word **CH** between the channel keys is its tile, and the key `l`; also on the number page) |
| media row (tall) | Rewind, Play, Pause (one tile that sends Play, a second tap Pause when the file has no toggle), Stop, Forward |

What is not matched (Info, Guide, Netflix, Colour keys, ...) goes to the page **More**: the old scrolling list of all the buttons, one tap sends. A tile is also reachable there when the names of a remote are unusual, and a small **sidecar file** next to the remote (`Samsung_TV_basic.layout.json`, `{"PWR": "Standby", "HOME": "Hub"}`) changes the assignment of one slot by the exact name.

## Pages and navigation

Pages: **Main** (this page), **123** (numbers, LAST, OK), **More** (list). Keyboard: the keys of the table (`n` for numbers, `r` for the list); touch: the tile `123`, and `MORE` on the number page.

The list of remotes stays as it is. The **last remote** and the **typed search** are not done yet (see the plan).

## Repeat

A held key must not send a new full frame again and again: Samsung32, NEC and RC5/SIRC each have their own **repeat frame** (NEC: a burst of 9 ms mark, 2.25 ms space and a stop pulse about every 108 ms; for SIRC the whole frame is sent again, RC5 toggles a bit; the exact repeat of Samsung32 has to be taken from the timings of the Flipper firmware, which gothi-ir already uses for the encoders, and checked on the monitor). The encoder gets `repeat(button)` besides `encode(button)`; the first press sends the frame, a hold longer than 400 ms continues with repeats until the key goes up. A protocol without a known repeat falls back to the whole frame at a slower rate.

## Safety and comfort

- Power: long press (touch) or a confirmation (keyboard), never a single slip.
- The driver `lirc_rx51` is loaded when the page opens and unloaded when it closes, as it is now. The batteries: one frame is about 70 ms of IR light, nothing is sent while no key is down.
- The user's gothi stays the owner of `/dev/lirc0`: nothing else may use it at the same time.

## Plan (1 to 4 are done)

1. the table names -> slots and the key table, with tests on the sample file and a few real names (no hardware)
2. the page: a `Scene` that draws the tiles and flashes the sent one, for 64 and 80 rows; the touch regions and the keys of the phone
3. repeat frames of NEC, Samsung32, SIRC, RC5 in `ir_lib.py` and a hold in the page
4. page More (the old list), the number page, the sidecar file
5. Power guard, last remote, search

Open: which keys reach SDL on the phone (volume keys, Fn combinations); whether a repeat frame is better than whole frames on the Samsung monitor (to be tested on the real device); how to present a missing button (dimmed tile or none).
