"""DC wheel motors on the robot HAT, driven directly from GPIO (BCM numbering).

Wiring checked by hand with motor_test.py: forward = first direction pin LOW, second HIGH.
"""
import subprocess

import lgpio

LEFT = (4, 26, 21)    # (enable, direction pin 1, direction pin 2)
RIGHT = (17, 27, 18)
PWM_FREQ = 1000


class Motors:
    def __init__(self):
        self.h = lgpio.gpiochip_open(0)
        self.pins = [p for side in (LEFT, RIGHT) for p in side]
        for p in self.pins:
            lgpio.gpio_claim_output(self.h, p, 0)
        self.running = False

    def _drive(self, side, speed):
        """speed -100..100: positive = forward, negative = backward."""
        en, p1, p2 = side
        forward = speed >= 0
        lgpio.gpio_write(self.h, p1, 0 if forward else 1)
        lgpio.gpio_write(self.h, p2, 1 if forward else 0)
        lgpio.tx_pwm(self.h, en, PWM_FREQ, min(abs(speed), 100))

    def spin(self, direction, speed=100):
        """Turn on the spot: direction 'left' or 'right'."""
        sign = 1 if direction == "right" else -1
        self._drive(LEFT, sign * speed)     # turning right: left wheels forward,
        self._drive(RIGHT, -sign * speed)   # right wheels backward
        self.running = True

    def stop(self):
        for en, p1, p2 in (LEFT, RIGHT):
            try:
                lgpio.tx_pwm(self.h, en, PWM_FREQ, 0)
            except lgpio.error:
                pass
            for p in (en, p1, p2):
                lgpio.gpio_write(self.h, p, 0)
        self.running = False

    def close(self):
        try:
            self.stop()
            for p in self.pins:
                lgpio.gpio_free(self.h, p)
            lgpio.gpiochip_close(self.h)
        finally:
            force_all_low()


def force_all_low():
    """Last-resort stop that works even if lgpio is in a bad state."""
    for p in LEFT + RIGHT:
        subprocess.run(["pinctrl", "set", str(p), "op", "dl"], check=False)
