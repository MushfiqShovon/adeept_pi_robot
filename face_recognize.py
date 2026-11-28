#!/usr/bin/env python3
"""Live face recognition on the robot camera, shown in a window on the Pi's screen.

Usage:  python3 ~/robot/face_recognize.py [--rotate 0|90|180|270]
Enrol people first with face_enroll.py. Press q or Esc to quit.
"""
import argparse
import time

import cv2

import facelib

DETECT_SCALE = 0.5        # detect on a half-size frame for speed
RECOGNISE_EVERY = 0.5     # seconds between (slow) recognition passes


parser = argparse.ArgumentParser(description="Live face recognition")
parser.add_argument("--rotate", type=int, default=0, choices=facelib.ROTATIONS,
                    help="rotate the image clockwise by this many degrees")
args = parser.parse_args()

facelib.setup_display()
detector = facelib.make_detector()
recognizer = facelib.make_recognizer()
known = facelib.load_known_faces(recognizer)
people = sorted({name for name, _ in known})
print(f"Loaded {len(known)} photo(s) of {len(people)} people: {', '.join(people) or 'none'}", flush=True)

picam2 = facelib.start_camera()
window = "Robot face recognition"
cv2.namedWindow(window, cv2.WINDOW_NORMAL)
fps, last = 0.0, time.time()
labelled, last_recognise = [], 0.0  # [((centre_x, centre_y), (name, score))]
try:
    while True:
        frame = facelib.read_frame(picam2, args.rotate)
        faces = facelib.detect(detector, frame, DETECT_SCALE)

        recognise_now = time.time() - last_recognise > RECOGNISE_EVERY
        new_labelled = []
        for f in faces:
            label = None if recognise_now else facelib.nearest_label(f, labelled)
            if label is None:
                feature = recognizer.feature(recognizer.alignCrop(frame, f))
                label = facelib.identify(recognizer, known, feature)
            new_labelled.append(((f[0] + f[2] / 2, f[1] + f[3] / 2), label))
            name, score = label
            color = (0, 255, 0) if name != "Unknown" else (0, 0, 255)
            x, y, w, h = f[:4].astype(int)
            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
            cv2.putText(frame, f"{name} ({score:.2f})", (x, max(y - 8, 15)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        labelled = new_labelled
        if recognise_now:
            last_recognise = time.time()

        now = time.time()
        fps = 0.9 * fps + 0.1 / max(now - last, 1e-6)
        last = now
        cv2.putText(frame, f"fps: {fps:.1f}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)

        cv2.imshow(window, frame)
        if facelib.window_closed(window):
            break
except KeyboardInterrupt:
    pass
finally:
    picam2.stop()
    cv2.destroyAllWindows()
