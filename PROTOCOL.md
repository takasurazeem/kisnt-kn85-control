# Kisnt KN85 configuration protocol

Recovered from the official *Kisnt KN85 Retro Beige Driver 1.0.3.0* (`DeviceDriver.exe`,
firmware `HFD64KC200 V1.09`). Verified on real hardware where marked ✅.

## Device

| Mode | VID:PID | Interface used | HID collection |
|---|---|---|---|
| USB cable | `05AC:024F` ("HFD KN85 Keyboard"; also `0C45:8006`) | MI_02 | usage page `0xFF13`, 64-byte feature report, no report ID |
| 2.4 GHz receiver | `05AC:024F` ("2.4G Wireless Receiver"; also `0C45:FEFE`) | MI_03 | usage page `0xFF60` usage `0x61`, 32-byte in/out reports |
| Bluetooth | – | – | not configurable |

The board borrows Apple's VID/PID, so Linux binds `hid-apple` to it.

## Wired transport ✅

Every packet is a 64-byte feature report (send with report ID 0). Command packets start with
`04 <cmd>`. After a command, read the feature report back: `04 <cmd> 00 <status>` with status
`01` = OK and `FF` = busy (resend). The driver waits 35 ms around each command.

A write session:

```
04 18                          begin            (04 19 for macros)
04 <area> 00 00 00 00 00 00 <n> open area, n = number of 64-byte data packets
<n data packets>               no acks; the payload ends with AA 55
04 02                          end
04 F0                          apply            (lighting and keymaps)
```

| Area | Meaning | Payload |
|---|---|---|
| `11` | keymap, base layer ✅ | 576-byte key table (9 packets) |
| `27` | keymap, Fn layer ✅ | 576-byte key table |
| `13` | lighting effect ✅ | 16-byte effect record (1 packet) |
| `23` | per-key colours ✅ | 576-byte colour table |
| `15` | macros (session starts with `04 19`) ✅ | macro blob |
| `17` | settings (open with byte 2 = 1) | 64-byte config record |
| `20` | live frame (no `04 18`, no `F0`) | 512 bytes = 128 × `[slot R G B]` ✅ ~36 fps |
| `28` | clock sync (TFT models) | – |
| `F5` | **read** per-key colours ✅ | 9 packets come back via get-feature |

## Records

**Effect** (16 bytes) ✅ `mode R G B 0 0 0 0 colorful brightness speed direction 0 0 AA 55`
brightness/speed 0–5, direction 0–3, colorful 1 = rainbow.

| mode | effect | caps | | mode | effect | caps |
|---|---|---|---|---|---|---|
| 0 | off | – | | 10 | Scrolling | 0x3B |
| 1 | Static | 0x31 | | 11 | Rolling | 0x37 |
| 2 | Single On | 0x33 | | 12 | Rotating | 0x37 |
| 3 | Single Off | 0x33 | | 13 | Explode | 0x33 |
| 4 | Glittering | 0x33 | | 14 | Launch | 0x33 |
| 5 | Fluttering | 0x33 | | 15 | Ripples | 0x33 |
| 6 | Colourful | 0x03 | | 16 | Flowing | 0x37 |
| 7 | Breath | 0x33 | | 17 | Pulsating | 0x33 |
| 8 | Spectrum | 0x03 | | 18 | Tilt | 0x37 |
| 9 | Outward | 0x33 | | 19 | Shuttle | 0x33 |
| 0x80 | per-key ("user") lighting, byte 9 = brightness | | | | | |

caps: `01` brightness · `02` speed · `04` direction 0/1 · `08` direction 2/3 · `10` colour · `20` colorful.

**Per-key table** ✅ 144 × `[slot R G B]`, last two bytes `AA 55`. Slot = key index (see `keys.py`).
Reading back returns values scaled by ≈ 0.745.

**Key table** ✅ 144 × 4-byte entries indexed by key slot, `AA 55` at the end:

| entry | action |
|---|---|
| `00 00 00 00` | default |
| `02 mods usage 00` | key / shortcut (mods = HID modifier bits); lone modifier `02 bit 00 00` |
| `01 01 mask 00` | mouse button (`01` L, `02` R, `03` double click, `04` M, `08` back, `10` forward) |
| `01 03 ±1 00` | wheel (`01` up, `FF` down) |
| `03 lo hi 00` | consumer usage (media, calculator, browser keys …) |
| `05 03 00 00` | disabled |
| `06 index mode count` | macro (mode 0 once, 1 N times, 2 toggle loop, 3 hold loop, 4 click) |
| `05 02 id 00` | host action (keyboard notifies the PC: `05 xx id`) |

**Settings** `00 01 winlock altf4lock alttablock fn_toggle sleep 00 debounce … AA 55`
(sleep 0 never / 1 = 1 min / 2 = 5 min / 3 = 30 min, debounce level 1–5; tail at byte 62).

**Macros** ✅ blob (≤ 0xE00 bytes): 100 × `[off_lo off_hi 0 0]` (`FF FF FF FF` = empty), then per
macro `[count_lo count_hi 0 0 0 0 0 0]` + `count` 4-byte actions:
`00 00 usage B0` key down · `00 00 usage 30` key up · `00 00 btn 90/10` mouse down/up ·
`lo hi 00 50` delay (ms, min 10). Padded to `n` packets where
`n = used/64 + (used%64 ? 2 : 1)`, with `AA 55` in the last two bytes.

## 2.4 GHz transport

32-byte output reports: `cmd len chunk data[28] checksum`, checksum = 8-bit sum of bytes 0–30.
The receiver replies with the same first three bytes. Payloads are the wired ones split into
28-byte chunks (576-byte tables → 21 frames, the last carrying 16 bytes).

| cmd | meaning |
|---|---|
| `03` / `0D` | single key, base / Fn |
| `05` | effect record (len 16), `05 01` = mode byte only |
| `07` | settings (16-byte record, tail at byte 14) |
| `09` | macro blob |
| `0B` | music frame: fore, back, amplitude, 21 band levels |
| `0C` | clock |
| `10` / `12` | keymap base / Fn |
| `14` | per-key table (after `05` with mode `0x80`) |
| `1F` | wake |
| `20 01` | status; byte 3 was meant to be battery %, but on a real KN85 (and in the official driver's own traffic) it is always 0 |

Notifications from the receiver: `05 A6 FF 01` keyboard online, `05 A6 FE 02` asleep,
`05 xx id` host action key pressed. On Windows these arrive on the vendor collection of
interface 2 (MI_02, usage page `0xFFFF`), not on MI_03.

## Battery

The 2.4 GHz status query above returns 0, and the wired protocol has no battery query. In
Bluetooth mode the keyboard exposes the standard GATT Battery Service (`0x180F`), which the OS
reads; the app takes the level from the OS (Windows device property
`{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2`, BlueZ `Battery Percentage`, macOS `BatteryPercent`).

### Why 2.4 GHz reports 0 (firmware analysis)

Static analysis of the official firmware, v1.09 (2025-10-30, checksum `0x4C4A`). The updater
`firmware/JX25176_…_HFD64KC200_V1.09_20251030_0x4C4A.exe` (a generic "HFD ISP Tool") carries it
unencrypted as resource `RCDATA 4000`, a 64 KiB flash image. Other resources name the chip
(`SN32F24xB`, `SN32F240B_32.hex`) and the IDs `05ac`/`024f`. A second image in the bundled ZIP
(`SN32F290.hex`) belongs to another product (`0C45:7141`). Nothing was flashed or executed.

- **Main MCU:** Sonix SN32F240B (Cortex-M0, 64 KB flash, 8 KB RAM, initial SP `0x20001B50`).
  It handles USB, lighting and the matrix. A separate wireless chip (2.4 GHz + Bluetooth, not
  identified) talks to it over **UART2** (`0x40012000`).
- **The MCU does not measure the battery.** The ADC (`0x40026000`) is never referenced, and its
  IRQ goes to the default handler. The wireless chip measures it, which is why Bluetooth's
  Battery Service has a real value.
- **2.4 GHz command dispatcher** at `0x4770`: copies the 32-byte frame to RAM, zeroes a reply
  buffer, echoes `cmd len chunk`, then switches on `cmd`. `02` returns 28 bytes from flash
  `0x9000` (device info, contains the USB IDs). `20` (status) stores **one byte from RAM
  `0x200001BD`** in reply byte 3, then fills in the checksum.
- **Only one writer of `0x200001BD`**, at `0x457C`, in the parser for messages *from* the
  wireless chip (function at `0x415E`). Those messages are `type value checksum`, with
  checksum = `type + value`. Type **`5C`** stores `value` as the battery level. Types `5A` and
  `5B` carry other state (`5B` sub-codes `21 22 23 31 32 33`).
- The MCU never requests a `5C` message, and the wired protocol never reads `0x200001BD`.
  Nothing in this image reads a charging state.

On a real KN85 the byte stays 0, even after Bluetooth use with the board kept powered through
the mode switch (cable plugged in). So the wireless chip's firmware never sends `5C`. A fix
needs a change to that chip's firmware. The SN32 firmware has no battery value of its own to
report, and no PC-side command makes the wireless chip send one.

## Reset

The driver has no reset command: "Reset" rewrites both keymaps with zeros, the default effect
(Rolling, rainbow, brightness 5, speed 3) and default settings; "Factory reset" also uploads an
empty macro table.
