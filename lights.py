"""Robot headlights: the WS2812 RGB LEDs on GPIO 12.

Driving WS2812 LEDs needs root, so the dashboard (which runs as a normal user)
calls ws_lights.py through `sudo -n` in the background. This needs passwordless
sudo, which Raspberry Pi OS sets up for the default user.
"""
import subprocess
import sys
from pathlib import Path

HELPER = Path(__file__).resolve().parent / "ws_lights.py"


class Lights:
    def __init__(self):
        if subprocess.run(["sudo", "-n", "true"], capture_output=True).returncode != 0:
            raise RuntimeError("passwordless sudo is needed to drive the WS2812 LEDs")
        self.on = False
        self.proc = None

    def _run(self, *args, wait=False):
        cmd = ["sudo", "-n", sys.executable, str(HELPER), *args]
        if wait:
            subprocess.run(cmd, capture_output=True, timeout=10)
        else:
            self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def set(self, on):
        if self.proc is not None:
            self.proc.wait(timeout=10)  # let the previous change finish so they apply in order
        self._run("on" if on else "off")
        self.on = on

    def close(self):
        if self.proc is not None:
            self.proc.wait(timeout=10)
        if self.on:
            self._run("off", wait=True)
            self.on = False
