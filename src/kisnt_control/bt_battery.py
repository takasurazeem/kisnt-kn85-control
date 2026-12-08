"""Battery level of a KN85 connected over Bluetooth.

In Bluetooth mode the keyboard exposes the standard GATT Battery Service
(0x180F), and the operating system already reads it for its own battery UI. We
take the value from the OS instead of opening a second GATT connection:

* Windows: the ``DEVPKEY_Bluetooth_Battery`` property on the ``BTHLE`` device.
* Linux:   BlueZ, via ``bluetoothctl info`` ("Battery Percentage").
* macOS:   the ``BatteryPercent`` key in the IORegistry.

The keyboard cannot be configured over Bluetooth, so this is read-only.
"""

from __future__ import annotations

import re
import subprocess
import sys

NAME_HINT = "KN85"


def read() -> int | None:
    """Battery percentage of a connected Bluetooth KN85, or None."""
    try:
        if sys.platform == "win32":
            return _read_windows()
        if sys.platform == "darwin":
            return parse_ioreg(_run(["ioreg", "-r", "-l", "-k", "BatteryPercent"]))
        if sys.platform.startswith("linux"):
            return _read_linux()
    except Exception:
        return None
    return None


def _run(cmd: list[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout


# -- Linux -----------------------------------------------------------------------
def _read_linux() -> int | None:
    for line in _run(["bluetoothctl", "devices", "Connected"]).splitlines():
        m = re.match(r"Device\s+([0-9A-Fa-f:]{17})\s+(.*)", line.strip())
        if m and NAME_HINT in m.group(2):
            return parse_bluetoothctl(_run(["bluetoothctl", "info", m.group(1)]))
    return None


def parse_bluetoothctl(text: str) -> int | None:
    """``Battery Percentage: 0x47 (71)`` -> 71."""
    if not re.search(r"Connected:\s*yes", text):
        return None
    m = re.search(r"Battery Percentage:\s*\S+\s*\((\d+)\)", text)
    return _clamp(int(m.group(1))) if m else None


# -- macOS -----------------------------------------------------------------------
def parse_ioreg(text: str) -> int | None:
    """Find the ``BatteryPercent`` of the IORegistry entry whose product names the KN85."""
    for block in re.split(r"\n(?=\+-o )", text):
        if NAME_HINT not in block:
            continue
        m = re.search(r'"BatteryPercent"\s*=\s*(\d+)', block)
        if m:
            return _clamp(int(m.group(1)))
    return None


# -- Windows ---------------------------------------------------------------------
# {104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2: battery level the OS read over GATT (BYTE)
_BATTERY_KEY = ("104EA319-6EE2-4701-BD47-8DDBF425BBE5", 2)
# {83DA6326-97A6-4088-9453-A1923F573B29} 15: the LE device is connected (BOOLEAN)
_CONNECTED_KEY = ("83DA6326-97A6-4088-9453-A1923F573B29", 15)
_FRIENDLY_NAME_KEY = ("A45C254E-DF1C-4EFD-8020-67D146A850E0", 14)


def _read_windows() -> int | None:  # pragma: no cover - Windows only
    import ctypes
    import uuid
    from ctypes import wintypes as W

    class GUID(ctypes.Structure):
        _fields_ = [("data", ctypes.c_ubyte * 16)]

    class DEVPROPKEY(ctypes.Structure):
        _fields_ = [("fmtid", GUID), ("pid", W.ULONG)]

    class SP_DEVINFO_DATA(ctypes.Structure):
        _fields_ = [("cbSize", W.DWORD), ("ClassGuid", GUID),
                    ("DevInst", W.DWORD), ("Reserved", ctypes.c_size_t)]

    def key(k: tuple[str, int]) -> DEVPROPKEY:
        g = GUID()
        g.data[:] = uuid.UUID(k[0]).bytes_le
        return DEVPROPKEY(g, k[1])

    sa = ctypes.WinDLL("setupapi", use_last_error=True)
    sa.SetupDiGetClassDevsW.restype = W.HANDLE
    sa.SetupDiGetClassDevsW.argtypes = [ctypes.c_void_p, W.LPCWSTR, W.HWND, W.DWORD]
    sa.SetupDiEnumDeviceInfo.argtypes = [W.HANDLE, W.DWORD, ctypes.POINTER(SP_DEVINFO_DATA)]
    sa.SetupDiGetDevicePropertyW.argtypes = [
        W.HANDLE, ctypes.POINTER(SP_DEVINFO_DATA), ctypes.POINTER(DEVPROPKEY),
        ctypes.POINTER(W.ULONG), ctypes.c_void_p, W.DWORD, ctypes.POINTER(W.DWORD), W.DWORD]
    sa.SetupDiDestroyDeviceInfoList.argtypes = [W.HANDLE]

    DIGCF_PRESENT, DIGCF_ALLCLASSES = 0x2, 0x4
    hdev = sa.SetupDiGetClassDevsW(None, "BTHLE", None, DIGCF_PRESENT | DIGCF_ALLCLASSES)
    if not hdev or hdev == W.HANDLE(-1).value:
        return None

    def prop(info: SP_DEVINFO_DATA, k: tuple[str, int]) -> bytes | None:
        buf = ctypes.create_string_buffer(512)
        ptype, need = W.ULONG(), W.DWORD()
        pk = key(k)
        if not sa.SetupDiGetDevicePropertyW(hdev, ctypes.byref(info), ctypes.byref(pk),
                                            ctypes.byref(ptype), buf, len(buf),
                                            ctypes.byref(need), 0):
            return None
        return buf.raw[:need.value]

    try:
        i = 0
        while True:
            info = SP_DEVINFO_DATA()
            info.cbSize = ctypes.sizeof(SP_DEVINFO_DATA)
            if not sa.SetupDiEnumDeviceInfo(hdev, i, ctypes.byref(info)):
                break
            i += 1
            name = prop(info, _FRIENDLY_NAME_KEY)
            if not name or NAME_HINT not in name.decode("utf-16-le", "ignore"):
                continue
            connected = prop(info, _CONNECTED_KEY)
            if connected is not None and not any(connected):   # DEVPROP_FALSE == 0
                continue
            level = prop(info, _BATTERY_KEY)
            if level:
                return _clamp(level[0])
        return None
    finally:
        sa.SetupDiDestroyDeviceInfoList(hdev)


def _clamp(v: int) -> int | None:
    return v if 0 <= v <= 100 else None
