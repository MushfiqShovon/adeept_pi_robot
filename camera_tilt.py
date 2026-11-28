"""Camera tilt servo on the robot HAT's PCA9685 (I2C 0x40).

Every position passes through clamp(), so the servo can never be sent outside
TILT_UP..TILT_DOWN, whatever the caller asks for.
"""
import time

from smbus2 import SMBus

PCA9685_ADDR = 0x40
MODE1, MODE2, PRESCALE, LED0_ON_L, ALL_LED_ON_L = 0x00, 0x01, 0xFE, 0x06, 0xFA

# Servo position in PCA9685 ticks (4096 per 20 ms at 50 Hz). On this robot a
# lower value tilts the camera up. Measured by hand: never go outside this range.
TILT_UP = 320      # highest the camera can look
TILT_DOWN = 520    # lowest the camera can look
TILT_MID = (TILT_UP + TILT_DOWN) // 2


def clamp(ticks):
    return int(max(TILT_UP, min(TILT_DOWN, round(ticks))))


class CameraTilt:
    def __init__(self, bus_number=1):
        self.bus = SMBus(bus_number)
        self.bus.write_byte_data(PCA9685_ADDR, MODE1, 0x10)    # sleep so the frequency can change
        self.bus.write_byte_data(PCA9685_ADDR, PRESCALE, 121)  # 25 MHz / (4096 * 50 Hz) - 1
        self.bus.write_byte_data(PCA9685_ADDR, MODE2, 0x04)    # totem-pole outputs
        self.bus.write_byte_data(PCA9685_ADDR, MODE1, 0x20)    # wake, register auto-increment
        time.sleep(0.01)
        # Start from wherever the servo was last left, if that is inside the safe range.
        on_off = self.bus.read_i2c_block_data(PCA9685_ADDR, LED0_ON_L, 4)
        last = on_off[2] | ((on_off[3] & 0x0F) << 8)
        self.position = last if TILT_UP <= last <= TILT_DOWN else TILT_MID
        self._write(self.position)

    def _write(self, ticks):
        ticks = clamp(ticks)
        # Same pulse on every channel, as the original robot code does (only the tilt servo is fitted).
        self.bus.write_i2c_block_data(PCA9685_ADDR, ALL_LED_ON_L, [0, 0, ticks & 0xFF, ticks >> 8])
        self.position = ticks

    def move_to(self, ticks):
        ticks = clamp(ticks)
        if ticks != self.position:
            self._write(ticks)
        return self.position

    def nudge(self, delta):
        return self.move_to(self.position + delta)

    def release(self):
        """Stop sending pulses so the servo no longer holds (or hums)."""
        self.bus.write_i2c_block_data(PCA9685_ADDR, ALL_LED_ON_L, [0, 0, 0, 0x10])

    def close(self):
        try:
            self.release()
        finally:
            self.bus.close()
