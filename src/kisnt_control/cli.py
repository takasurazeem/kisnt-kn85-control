"""Small command-line interface (handy for scripts and testing)."""

from __future__ import annotations

import argparse

from . import protocol as P
from .device import Keyboard
from .transport import find_devices


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kisnt-control", description="Kisnt KN85 command line")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list connected KN85 interfaces")
    eff = sub.add_parser("effect", help="set a built-in lighting effect")
    eff.add_argument("mode", help="effect name or number, e.g. static, breath, 11")
    eff.add_argument("--color", default="ff6e00", help="hex colour, e.g. ff6e00")
    eff.add_argument("--rainbow", action="store_true", help="use rainbow colours")
    eff.add_argument("--brightness", type=int, default=5)
    eff.add_argument("--speed", type=int, default=3)
    eff.add_argument("--direction", type=int, default=0)
    sub.add_parser("off", help="turn the backlight off")
    args = ap.parse_args(argv)

    if args.cmd == "list":
        devs = find_devices()
        if not devs:
            print("No KN85 found")
            return 1
        for d in devs:
            print(f"{d.kind:9s} {d.product:28s} {d.path.decode(errors='replace')}")
        return 0

    kb = Keyboard.open()
    try:
        if args.cmd == "off":
            kb.set_effect(P.Effect(mode=0))
        elif args.cmd == "effect":
            by_name = {e.name.lower().replace(" ", ""): e.mode for e in P.EFFECTS}
            key = args.mode.lower().replace(" ", "").replace("-", "")
            mode = int(key) if key.isdigit() else by_name.get(key)
            if mode is None:
                ap.error(f"unknown effect {args.mode!r}; choose from: " + ", ".join(e.name for e in P.EFFECTS))
            c = args.color.lstrip("#")
            rgb = (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
            kb.set_effect(P.Effect(mode=mode, color=rgb, colorful=args.rainbow,
                                   brightness=args.brightness, speed=args.speed,
                                   direction=args.direction))
        print(f"OK ({kb.connection})")
    finally:
        kb.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
