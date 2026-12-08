from kisnt_control import bt_battery, transport


# -- Bluetooth battery parsing ------------------------------------------------------
BLUETOOTHCTL = """Device FC:B0:72:71:7D:CC (public)
	Name: KN85 BT-3
	Paired: yes
	Connected: yes
	Battery Percentage: 0x47 (71)
"""


def test_bluetoothctl_battery():
    assert bt_battery.parse_bluetoothctl(BLUETOOTHCTL) == 71


def test_bluetoothctl_disconnected_is_ignored():
    assert bt_battery.parse_bluetoothctl(BLUETOOTHCTL.replace("Connected: yes", "Connected: no")) is None


def test_bluetoothctl_without_battery():
    assert bt_battery.parse_bluetoothctl("Device X\n\tConnected: yes\n") is None


IOREG = """+-o AppleDeviceManagementHIDEventService  <class AppleDeviceManagementHIDEventService>
    {
      "Product" = "Magic Mouse"
      "BatteryPercent" = 40
    }
+-o AppleDeviceManagementHIDEventService  <class AppleDeviceManagementHIDEventService>
    {
      "Product" = "KN85 BT-3"
      "BatteryPercent" = 71
    }
"""


def test_ioreg_picks_the_kn85():
    assert bt_battery.parse_ioreg(IOREG) == 71


def test_ioreg_without_kn85():
    assert bt_battery.parse_ioreg(IOREG.replace("KN85 BT-3", "Other")) is None


# -- receiver notification channel ----------------------------------------------------
RECEIVER = [
    {"path": b"mi3", "usage_page": 0xFF60, "usage": 0x61, "interface_number": 3,
     "product_string": "2.4G Wireless Receiver"},
    {"path": b"mi2-kbd", "usage_page": 0x01, "usage": 0x06, "interface_number": 2,
     "product_string": "2.4G Wireless Receiver"},
    {"path": b"mi2-vendor", "usage_page": 0xFFFF, "usage": 0x01, "interface_number": 2,
     "product_string": "2.4G Wireless Receiver"},
]


def test_receiver_gets_notify_path(monkeypatch):
    class FakeHid:
        @staticmethod
        def enumerate(vid, pid):
            return RECEIVER if (vid, pid) == (0x05AC, 0x024F) else []
    monkeypatch.setattr(transport, "_hid", FakeHid)
    monkeypatch.setattr(transport.sys, "platform", "win32")
    (found,) = transport.find_devices()
    assert found.kind == "wireless" and found.path == b"mi3"
    assert found.notify_path == b"mi2-vendor"


def test_linux_falls_back_to_interface_2(monkeypatch):
    infos = [d for d in RECEIVER if d["usage_page"] != 0xFFFF]
    monkeypatch.setattr(transport.sys, "platform", "linux")
    assert transport._notify_path(infos) == b"mi2-kbd"
    monkeypatch.setattr(transport.sys, "platform", "win32")
    assert transport._notify_path(infos) is None
