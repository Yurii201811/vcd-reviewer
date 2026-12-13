

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = str(ROOT / "vcd-reviewer.py")
SAMPLE = str(ROOT / "examples" / "sample.vcd")


def run(*args):
    """Run vcd-reviewer.py with the given options and return the result."""
    return subprocess.run([sys.executable, SCRIPT, *args],
                          capture_output=True, text=True)


def test_version_option_prints_a_version():
    result = run("--version")
    assert result.returncode == 0
    assert "vcdreviewer" in result.stdout


def test_missing_file_gives_a_friendly_error():
    result = run("-l", "this-file-does-not-exist.vcd")
    assert result.returncode != 0
    assert "cannot read file" in result.stderr


def test_sample_file_produces_a_report():
    result = run("-l", SAMPLE)
    assert result.returncode == 0
    assert "Summary:" in result.stdout
    assert "tb.clk" in result.stdout


def test_uppercase_x_and_z_raise_stuck_unknown(tmp_path):
    """Signals stuck at X, Z, or bXXXX must warn, same as lowercase x."""
    vcd = tmp_path / "stuck.vcd"
    vcd.write_text(
        "$timescale 1ns $end\n"
        "$scope module tb $end\n"
        "$var wire 1 ! stuck_x $end\n"
        "$var wire 1 \" stuck_z $end\n"
        "$var wire 4 # stuck_bus $end\n"
        "$var wire 1 $ known $end\n"
        "$var wire 1 % lower_x $end\n"
        "$upscope $end\n"
        "$enddefinitions $end\n"
        "#0\n"
        "X!\n"
        "Z\"\n"
        "bXXXX #\n"
        "0$\n"
        "x%\n"
        "#10\n"
        "X!\n"
        "Z\"\n"
        "bXXXX #\n"
        "0$\n"
        "x%\n"
    )
    result = run("-l", str(vcd))
    assert result.returncode == 0, result.stderr
    notes = {}
    for line in result.stdout.splitlines():
        for name in ("tb.stuck_x", "tb.stuck_z", "tb.stuck_bus",
                     "tb.known", "tb.lower_x"):
            if line.startswith(name):
                notes[name] = line
    assert "WARNING: stuck at X/Z" in notes["tb.stuck_x"]
    assert "WARNING: stuck at X/Z" in notes["tb.stuck_z"]
    assert "WARNING: stuck at X/Z" in notes["tb.stuck_bus"]
    assert "WARNING: stuck at X/Z" in notes["tb.lower_x"]
    assert "WARNING: stuck at X/Z" not in notes["tb.known"]
    assert "4 warning(s)" in result.stdout


def test_long_signal_name_keeps_columns_aligned(tmp_path):
    long_name = "internal_clock_signal_with_a_very_long_name"

    vcd_content = f"""$timescale 1ns $end
$scope module tb $end
$scope module cpu $end
$scope module instruction_decoder $end
$var wire 1 ! {long_name} $end
$upscope $end
$upscope $end
$upscope $end
$enddefinitions $end
#0
0!
#5
1!
#10
0!
"""
    vcd_file = tmp_path / "long-name.vcd"
    vcd_file.write_text(vcd_content)

    result = run("-l", str(vcd_file))

    assert result.returncode == 0

    lines = result.stdout.splitlines()
    header = next(line for line in lines if "Width" in line)
    signal_line = next(line for line in lines if long_name in line)

    width_position = header.index("Width")
    assert signal_line[width_position:].lstrip().startswith("1")


def test_picosecond_timescale_reports_correct_clock_frequency(tmp_path):
    vcd_file = tmp_path / "ps-clock.vcd"
    vcd_file.write_text("""$timescale 1ps $end
$scope module tb $end
$var wire 1 ! clk $end
$upscope $end
$enddefinitions $end
#0
1!
#5
0!
#10
1!
#15
0!
#20
1!
""")

    result = run("-l", str(vcd_file))
    assert result.returncode == 0
    assert "100 GHz" in result.stdout


def test_spaced_picosecond_timescale_reports_correct_clock_frequency(tmp_path):
    vcd_file = tmp_path / "10ps-clock.vcd"
    vcd_file.write_text("""$timescale 10 ps $end
$scope module tb $end
$var wire 1 ! clk $end
$upscope $end
$enddefinitions $end
#0
1!
#5
0!
#10
1!
#15
0!
#20
1!
""")

    result = run("-l", str(vcd_file))
    assert result.returncode == 0
    assert "10 GHz" in result.stdout
