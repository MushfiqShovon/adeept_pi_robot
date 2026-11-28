#!/usr/bin/env python3
"""Live face detection on the robot camera, shown in a window on the Pi's screen.

Usage:  python3 ~/robot/face_detect.py [--rotate 0|90|180|270]
Press q or Esc in the window (or Ctrl+C in the terminal) to quit.
"""
import argparse
import time

import cv2
from picamera2 import Picamera2

CASCADE = "/usr/share/opencv4/haarcascades/haarcascade_frontalface_default.xml"
ROTATIONS = {
    0: None,
    90: cv2.ROTATE_90_CLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}

parser = argparse.ArgumentParser(description="Live face detection")
parser.add_argument("--rotate", type=int, default=0, choices=ROTATIONS,
                    help="rotate the image clockwise by this many degrees")
args = parser.parse_args()

detector = cv2.CascadeClassifier(CASCADE)
if detector.empty():
    raise SystemExit(f"Could not load face model: {CASCADE}")

picam2 = Picamera2()
# RGB888 in picamera2 is laid out as BGR in memory, which is what OpenCV expects.
picam2.configure(picam2.create_preview_configuration(main={"size": (640, 480), "format": "RGB888"}))
picam2.start()

window = "Robot face detector"
cv2.namedWindow(window, cv2.WINDOW_NORMAL)
fps, last = 0.0, time.time()
try:
    while True:
        frame = picam2.capture_array()
        if ROTATIONS[args.rotate] is not None:
            frame = cv2.rotate(frame, ROTATIONS[args.rotate])

        gray = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
        faces = detector.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5, minSize=(40, 40))
        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)

        now = time.time()
        fps = 0.9 * fps + 0.1 / max(now - last, 1e-6)
        last = now
        cv2.putText(frame, f"faces: {len(faces)}  fps: {fps:.1f}", (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

        cv2.imshow(window, frame)
        if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
            break
        if cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1:
            break
except KeyboardInterrupt:
    pass
finally:
    picam2.stop()
    cv2.destroyAllWindows()
