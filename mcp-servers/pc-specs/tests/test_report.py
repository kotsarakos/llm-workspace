from pc_specs_mcp.report import SECTIONS, render


def test_memory():
    module = {"Capacity": 4 * 1024**3, "ConfiguredClockSpeed": 5600, "SMBIOSMemoryType": 35, "Manufacturer": "MakerX"}
    rows = {
        "memory.modules": [module] * 8,
        "memory.usage": [{"TotalVisibleMemorySize": 32 * 1024**2, "FreePhysicalMemory": 16 * 1024**2}],
    }
    assert render(["memory"], rows).splitlines() == [
        "RAM installed: 32 GB LPDDR5 at 5600 MT/s, made by MakerX",
        "RAM usable: 32.0 GB, free now: 16.0 GB",
    ]


BATTERY = {
    "battery.battery": [{"EstimatedChargeRemaining": 70, "EstimatedRunTime": 125}],
    "battery.status": [{"PowerOnline": False, "Charging": False, "Discharging": True}],
    "battery.full": [{"FullChargedCapacity": 60000}],
    "battery.cycles": [{"CycleCount": 50}],
}


def test_battery_without_design_capacity_does_not_guess_health():
    text = render(["battery"], BATTERY)
    assert "70%, on battery power" in text
    assert "time left: 2 h 5 min" in text
    assert "60.0 Wh" in text and "cycles: 50" in text
    assert "health: unknown" in text


def test_battery_health():
    text = render(["battery"], BATTERY | {"battery.design": [{"DesignedCapacity": 75000}]})
    assert "health: 80% of the original 75.0 Wh" in text


def test_battery_plugged_in_hides_placeholder_runtime():
    rows = BATTERY | {
        "battery.battery": [{"EstimatedChargeRemaining": 80, "EstimatedRunTime": 71582788}],
        "battery.status": [{"PowerOnline": True, "Charging": False}],
    }
    text = render(["battery"], rows)
    assert "plugged in, not charging" in text and "time left" not in text


def test_no_battery():
    assert render(["battery"], {}) == "No battery was found."


def test_vram_only_from_trusted_source():
    rows = {"gpu.gpu": [{"Name": "RTX"}, {"Name": "Arc"}], "gpu.vram": [{"DriverDesc": "RTX", "Bytes": 8 * 1024**3}]}
    assert render(["gpu"], rows).splitlines() == ["Graphics: RTX, 8 GB dedicated memory", "Graphics: Arc"]


def test_repeated_model_name():
    rows = {"system.computer": [{"Manufacturer": "MakerX", "Model": "Laptop 14 AB12_AB12"}]}
    assert render(["system"], rows) == "Computer: MakerX Laptop 14 AB12"


def test_storage_and_display():
    rows = {
        "storage.disks": [{"FriendlyName": "D", "MediaType": 4, "BusType": 17, "Size": 10**12, "HealthStatus": 0}],
        "storage.volumes": [{"DeviceID": "C:", "Size": 10**12, "FreeSpace": 6 * 10**11}],
        "display.size": [{"MaxHorizontalImageSize": 30, "MaxVerticalImageSize": 19}],
    }
    assert render(["storage", "display"], rows).splitlines() == [
        "Disk: D, 1000 GB NVMe SSD, health: healthy",
        "Drive C: 600 GB free of 1000 GB",
        "Screen size: about 14 inches",
    ]


def test_missing_data_never_crashes():
    text = render(list(SECTIONS), {})
    assert "cpu: not available" in text
