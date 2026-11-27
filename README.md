# gothi-ir

A module for [gothi](https://github.com/n900-resurrection/n900-gothi): **Infrared** in the menu **Modules**. A list of remotes (Flipper `.ir` files), and for each of them a page that **looks like a remote control**: power and source on top, a ring of arrows with OK, two rockers (volume, channel), back / home / menu and a page of numbers. The buttons are sent with the infrared transmitter of the N900.

| the remote | a key pressed | tall screen |
|---|---|---|
| ![Remote](screenshots/remote-main.png) | ![Pressed](screenshots/remote-pressed.png) | ![Tall](screenshots/remote-main-tall.png) |

| numbers | More | the list of remotes |
|---|---|---|
| ![Numbers](screenshots/remote-numbers.png) | ![More](screenshots/remote-more.png) | ![Remotes](screenshots/remotes.png) |

*(Screenshots are rendered on a computer with the same code and the sample remote; a dotted tile is a button that the remote does not have.)*

### The remote page

Which key of the page sends which button of the file is decided **by name** (`Power`, `Vol_up`, `Ok`, `Return`, `Num_5`, ...; the names repeat across the Flipper collections); what has no key is in **More** (the old list). Details and the reasons: [docs/remote-layout.md](docs/remote-layout.md).

- **Keyboard slid out: the phone is the remote.** The d-pad sends the arrows, Enter is OK, Backspace is Return, digits (Fn + the top row) are the numbers, `+` `-` volume, `m` mute, `c` `v` channel, `h` home, `s` source, `i` info, `n` the number page, `r` More, `p` power (press twice). **Esc or Ctrl leave.** A key that you hold repeats the way the protocol does it (volume and arrows move smoothly). The table is in the code (`slots.KEYS`); your own changes go to `~/.config/gothi/ir-keys.json`, e.g. `{"x": "Netflix", "m": null}`.
- **Touch (Settings > Tap the screen):** a touch on a tile sends at once, a finger that stays on an arrow or a rocker repeats. **Power needs a long press** (the tile fills up). **VOL** between the volume keys is Mute, **CH** is the previous channel.
- A file `Name.layout.json` next to `Name.ir` forces a key to a button by its exact name: `{"PWR": "Standby"}`.

## Where to put the remotes

The remotes are **Flipper `.ir` files** (the format is [documented by Flipper](https://developer.flipper.net/flipperzero/doxygen/infrared_file_format.html)): files learned with a Flipper, or from the community collections of such files (check the licence of a collection before you redistribute it). The module looks in these folders **every time it is opened**, so a new file needs no restart:

| folder | for |
|---|---|
| `/opt/gothi/ir/` | remotes that come in packages (the sample `Samsung_TV_basic.ir`: 34 buttons, arrows, Ok, Return, Home, Menu, channels, playback, digits) |
| **`~/MyDocs/gothi/ir/`** | **yours**: copy files there from a computer with the phone as USB mass storage, or upload them with the file server module (it shares `MyDocs`) |
| `~/.config/gothi/ir/` | yours, hidden from the file manager |

Subfolders are fine (up to three levels: `Samsung/TV/Basic.ir` is shown as `Samsung/TV/Basic`); a file with the same name in a later folder replaces the earlier one. `GOTHI_IR` (folders separated by colons) replaces the list, for development.

## What it sends

NEC (also the ext, 42 and 42ext variants), Samsung32, SIRC (12, 15 and 20 bits), RC5 and **raw** signals. The timings are those of the Flipper firmware, and the tests decode every frame again and compare the fields. RC6, Kaseikyo and RCA are not supported yet: such a button says so instead of sending something wrong.

**The N900 can only send; it cannot learn a remote**, because its driver (`lirc_rx51`) is a transmitter and the phone has no infrared receiver. To get a remote you need the file from a Flipper or a collection, or a receiver that captures the signal (an ESP32 on the USB host is planned in the gothi issues).

## How it works

`/dev/lirc0` exists only while the kernel driver is loaded. The module loads it with `/opt/pierogi/bin/loadRX51Module` through `sudo` (the package `pierogi` ships the script and the sudoers rule that lets the user run it without a password), sets the carrier and the duty cycle with `ioctl`, writes the timings (an odd number of microsecond values, a mark first and last, at most 255) and **unloads the driver when you leave the module**. Without pierogi the entry is not shown.

## Tested and not tested

The tests (`python3 -m unittest discover -s tests`, no phone needed) cover the parser, every encoder, the device access on a file in place of the device and the screens. `make -C apps/gothi-ir test` runs on the phone and loads the driver, reads the features (`0x302`: pulses, carrier and duty cycle), sets the carrier and the duty cycle, and unloads it; **it never sends anything**.

**Not tested:** that a real device reacts to a signal (no remote has been sent yet). The sample is a Samsung TV (Samsung32, address 07, from the commonly published tables). A Samsung Smart Monitor answers to the first buttons (Mute, volume, Source, Power, tried by the owner); the arrows and the rest come from the tables only. Try a harmless button first, not *Power*.

Package: `gothi-ir`, depends on `gothi (>= 0.13.0)` (the touch down and up events and the key repeat flag), recommends `pierogi`.

The repeat of a held NEC key is the short burst of the protocol; for the other protocols the frame is sent again every 108 ms (SIRC 45 ms, RC5 114 ms with the same toggle bit). That the Samsung monitor reacts to the repeats the way a real remote does has **not been tested** on the real device.
