"""Shared helpers for face enrolment and recognition (OpenCV YuNet + SFace)."""
import json
import os
from pathlib import Path

import cv2
import numpy as np
from picamera2 import Picamera2

ROBOT_DIR = Path(__file__).resolve().parent
MODEL_DIR = ROBOT_DIR / "models"
FACES_DIR = ROBOT_DIR / "faces"
DETECTOR_MODEL = MODEL_DIR / "face_detection_yunet_2022mar.onnx"
RECOGNIZER_MODEL = MODEL_DIR / "face_recognition_sface_2021dec.onnx"

# SFace cosine similarity above this counts as the same person (OpenCV's recommended value).
MATCH_THRESHOLD = 0.363
FRAME_SIZE = (640, 480)
ROTATIONS = {
    0: None,
    90: cv2.ROTATE_90_CLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}


def make_detector(size=FRAME_SIZE):
    return cv2.FaceDetectorYN.create(str(DETECTOR_MODEL), "", size, 0.9, 0.3, 5000)


def make_recognizer():
    return cv2.FaceRecognizerSF.create(str(RECOGNIZER_MODEL), "")


def start_camera():
    picam2 = Picamera2()
    # RGB888 in picamera2 is laid out as BGR in memory, which is what OpenCV expects.
    picam2.configure(picam2.create_preview_configuration(main={"size": FRAME_SIZE, "format": "RGB888"}))
    picam2.start()
    return picam2


def read_frame(picam2, rotate=0, timeout=None):
    """Grab the next frame. With a timeout, raises TimeoutError if the camera stops delivering frames."""
    frame = picam2.capture_array(wait=timeout) if timeout else picam2.capture_array()
    if ROTATIONS[rotate] is not None:
        frame = cv2.rotate(frame, ROTATIONS[rotate])
    return np.ascontiguousarray(frame)


def detect(detector, frame, scale=1.0):
    """Return YuNet face rows (x, y, w, h, 5 landmarks, score) in full-frame coordinates.

    A scale below 1 runs detection on a shrunken copy, which is much faster on the Pi.
    """
    small = frame if scale == 1.0 else cv2.resize(frame, None, fx=scale, fy=scale)
    h, w = small.shape[:2]
    detector.setInputSize((w, h))
    _, faces = detector.detect(small)
    if faces is None:
        return []
    if scale != 1.0:
        faces[:, :14] /= scale
    return faces


def load_known_faces(recognizer):
    """Return a list of (name, feature) for every saved face crop in faces/<name>/."""
    known = []
    if not FACES_DIR.is_dir():
        return known
    for person in sorted(p for p in FACES_DIR.iterdir() if p.is_dir()):
        for img_path in sorted(person.glob("*.jpg")):
            crop = cv2.imread(str(img_path))
            if crop is not None:
                known.append((person.name, recognizer.feature(crop)))
    return known


def identify(recognizer, known, feature):
    """Return (name, score) of the best match, or ("Unknown", score) below the threshold."""
    best_name, best_score = "Unknown", 0.0
    for name, ref in known:
        score = recognizer.match(feature, ref, cv2.FaceRecognizerSF_FR_COSINE)
        if score > best_score:
            best_name, best_score = name, score
    if best_score < MATCH_THRESHOLD:
        best_name = "Unknown"
    return best_name, best_score


def nearest_label(face, labelled):
    """Reuse the label of the closest previously recognised face, if it is near enough.

    labelled is a list of ((centre_x, centre_y), label) from an earlier frame.
    """
    cx, cy = face[0] + face[2] / 2, face[1] + face[3] / 2
    best, best_dist = None, face[2]  # must be within one face-width
    for (px, py), label in labelled:
        dist = ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
        if dist < best_dist:
            best, best_dist = label, dist
    return best


def valid_name(name):
    return bool(name) and "/" not in name and not name.startswith(".")


def load_introduction(name):
    try:
        with open(FACES_DIR / name / "info.json") as f:
            return json.load(f).get("introduction", "")
    except (OSError, ValueError):
        return ""


def save_introduction(name, introduction):
    person_dir = FACES_DIR / name
    person_dir.mkdir(parents=True, exist_ok=True)
    with open(person_dir / "info.json", "w") as f:
        json.dump({"name": name, "introduction": introduction}, f, indent=2)


def setup_display():
    """Point OpenCV windows at the Pi's desktop when run from a non-desktop shell."""
    os.environ.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    os.environ.setdefault("WAYLAND_DISPLAY", "wayland-1")
    os.environ.setdefault("DISPLAY", ":0")


def window_closed(window):
    key = cv2.waitKey(1) & 0xFF
    return key in (ord("q"), 27) or cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1
