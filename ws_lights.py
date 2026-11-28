#!/usr/bin/env python3
"""Set the robot's WS2812 RGB LEDs (data on GPIO 12). Needs root for the PWM/DMA hardware.

Usage:  sudo python3 ws_lights.py on            # white headlights
        sudo python3 ws_lights.py off
        sudo python3 ws_lights.py color R G B   # 0-255 each
The LEDs keep their colour after this script exits.
"""
import sys

from rpi_ws281x import Color, PixelStrip

LED_COUNT = 16        # matches Adeept's original code; extra pixels are harmless
LED_PIN = 12          # PWM0
LED_FREQ_HZ = 800000
LED_DMA = 10
LED_BRIGHTNESS = 255
LED_INVERT = False
LED_CHANNEL = 0


def main(args):
    if args[:1] == ["on"]:
        rgb = (255, 255, 255)
    elif args[:1] == ["off"]:
        rgb = (0, 0, 0)
    elif args[:1] == ["color"] and len(args) == 4:
        rgb = tuple(max(0, min(255, int(v))) for v in args[1:])
    else:
        raise SystemExit(__doc__)
    strip = PixelStrip(LED_COUNT, LED_PIN, LED_FREQ_HZ, LED_DMA, LED_INVERT, LED_BRIGHTNESS, LED_CHANNEL)
    strip.begin()
    for i in range(strip.numPixels()):
        strip.setPixelColor(i, Color(*rgb))
    strip.show()


if __name__ == "__main__":
    main(sys.argv[1:])
