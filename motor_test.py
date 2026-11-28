#!/usr/bin/env python3
"""Motor test: runs the left wheels, then the right wheels, forward and backward for 1 s each.

Usage:  python3 ~/robot/motor_test.py [speed 1-100]
Lift the robot so the wheels are off the ground first. On 5 V USB power the motors
may only hum at low speed; use the 18650 batteries (switch on "From Vin").
"""
import sys
import time, lgpio
# Motor wiring on this robot (BCM), checked by hand. forward = pin1 LOW, pin2 HIGH
SIDES = {"LEFT": (4, 26, 21), "RIGHT": (17, 27, 18)}  # (enable, pin1, pin2)
SPEED = int(sys.argv[1]) if len(sys.argv) > 1 else 100
h = lgpio.gpiochip_open(0)
all_pins = [p for s in SIDES.values() for p in s]
for p in all_pins:
    lgpio.gpio_claim_output(h, p, 0)

def stop():
    for en, p1, p2 in SIDES.values():
        try:
            lgpio.tx_pwm(h, en, 1000, 0)   # duty 0 stops the PWM
        except lgpio.error:
            pass
        for p in (en, p1, p2):
            lgpio.gpio_write(h, p, 0)

def run(side, direction):
    en, p1, p2 = SIDES[side]
    fwd = direction == "forward"
    lgpio.gpio_write(h, p1, 0 if fwd else 1)
    lgpio.gpio_write(h, p2, 1 if fwd else 0)
    lgpio.tx_pwm(h, en, 1000, SPEED)
    print(f"{time.strftime('%H:%M:%S')}  {side:5s} {direction:8s} ...", flush=True)
    time.sleep(1.0)
    stop()
    time.sleep(1.5)

try:
    print("Starting in 3 seconds — wheels must be off the ground", flush=True)
    time.sleep(3)
    for side in ("LEFT", "RIGHT"):
        for direction in ("forward", "backward"):
            run(side, direction)
finally:
    try:
        stop()
    finally:
        import subprocess  # belt and braces: force every motor pin low
        for p in all_pins:
            subprocess.run(["pinctrl", "set", str(p), "op", "dl"])
    for p in all_pins:
        lgpio.gpio_free(h, p)
    lgpio.gpiochip_close(h)
    print("All motors stopped.", flush=True)
