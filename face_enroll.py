#!/usr/bin/env python3
"""Save a person's face so face_recognize.py can recognise them.

Usage:  python3 ~/robot/face_enroll.py --name Shovon [--count 10] [--rotate 0|90|180|270]
Look at the camera and turn your head slightly; a photo is saved every half second
while exactly one face is visible. Press q or Esc to stop early.
"""
import argparse
import time

import cv2

import facelib

parser = argparse.ArgumentParser(description="Enrol a face")
parser.add_argument("--name", required=True, help="person's name (used as the folder name)")
parser.add_argument("--count", type=int, default=10, help="number of photos to save")
parser.add_argument("--rotate", type=int, default=0, choices=facelib.ROTATIONS,
                    help="rotate the image clockwise by this many degrees")
args = parser.parse_args()

name = args.name.strip()
if not facelib.valid_name(name):
    raise SystemExit("Please give a simple name, e.g. --name Shovon")

person_dir = facelib.FACES_DIR / name
person_dir.mkdir(parents=True, exist_ok=True)
start_index = len(list(person_dir.glob("*.jpg")))

facelib.setup_display()
detector = facelib.make_detector()
recognizer = facelib.make_recognizer()
picam2 = facelib.start_camera()

window = f"Enrolling {name}"
cv2.namedWindow(window, cv2.WINDOW_NORMAL)
saved, last_save = 0, 0.0
try:
    while saved < args.count:
        frame = facelib.read_frame(picam2, args.rotate)
        faces = facelib.detect(detector, frame)

        if len(faces) == 1 and time.time() - last_save > 0.5:
            crop = recognizer.alignCrop(frame, faces[0])
            cv2.imwrite(str(person_dir / f"{start_index + saved:03d}.jpg"), crop)
            saved += 1
            last_save = time.time()
            print(f"saved {saved}/{args.count}", flush=True)

        for f in faces:
            x, y, w, h = f[:4].astype(int)
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 200, 255), 2)
        status = f"{name}: {saved}/{args.count}"
        if len(faces) != 1:
            status += "  (need exactly one face)"
        cv2.putText(frame, status, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)

        cv2.imshow(window, frame)
        if facelib.window_closed(window):
            break
except KeyboardInterrupt:
    pass
finally:
    picam2.stop()
    cv2.destroyAllWindows()

print(f"Done: {saved} new photo(s) of {name} in {person_dir}")
