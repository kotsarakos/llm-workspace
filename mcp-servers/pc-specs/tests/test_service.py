from pc_specs_mcp import linux
from pc_specs_mcp.config import Settings
from pc_specs_mcp.report import SECTIONS, render
from pc_specs_mcp.service import get_pc_specs
from pc_specs_mcp.windows import SpecsError


def test_reads_only_the_requested_part():
    asked = []

    def collector(parts):
        asked.append(parts)
        return {}

    get_pc_specs("battery", collector)
    get_pc_specs("all", collector)
    assert asked == [["battery"], list(SECTIONS)]


def test_unknown_part_never_reaches_the_collector():
    def collector(_parts):
        raise AssertionError

    assert get_pc_specs("'; Remove-Item C:", collector).startswith("Failed: unknown part")


def test_errors_become_messages():
    def collector(_parts):
        raise SpecsError("Windows did not answer in time.")

    assert get_pc_specs("cpu", collector) == "Failed: Windows did not answer in time."


def test_linux_collector(tmp_path):
    bat = tmp_path / "sys/class/power_supply/BAT0"
    bat.mkdir(parents=True)
    files = {
        "capacity": 80,
        "status": "Discharging",
        "energy_full": 45000000,
        "energy_full_design": 50000000,
        "cycle_count": 12,
    }
    for name, value in files.items():
        (bat / name).write_text(f"{value}\n")
    (tmp_path / "proc").mkdir()
    (tmp_path / "proc/meminfo").write_text("MemTotal: 16777216 kB\nMemAvailable: 8388608 kB\n")
    (tmp_path / "proc/cpuinfo").write_text("model name : Test CPU\ncpu cores : 4\n\nmodel name : other\n")
    text = render(list(SECTIONS), linux.collect(list(SECTIONS), tmp_path))
    assert "Battery charge: 80%, on battery power" in text
    assert "health: 90% of the original 50.0 Wh" in text
    assert "RAM usable: 16.0 GB, free now: 8.0 GB" in text
    assert "Test CPU, 4 cores" in text


def test_defaults_need_no_configuration():
    assert Settings(_env_file=None).pc_specs_mcp_host == "127.0.0.1"
