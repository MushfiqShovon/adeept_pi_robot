#!/usr/bin/env python3
"""Robot face recognition app: live camera, add people with an introduction, manage them.

Usage:  python3 ~/robot/face_app.py [--rotate 0|90|180|270]
"""
import argparse
import html
import shutil
import sys
import time

import cv2
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QImage, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
    QSizePolicy, QTabWidget, QVBoxLayout, QWidget,
)

import facelib

DETECT_SCALE = 0.5        # detect on a half-size frame for speed
RECOGNISE_EVERY = 0.5     # seconds between (slow) recognition passes
CAPTURE_COUNT = 10        # photos saved per new person
CAPTURE_GAP = 0.5         # seconds between saved photos


class FaceApp(QMainWindow):
    def __init__(self, rotate):
        super().__init__()
        self.rotate = rotate
        self.setWindowTitle("Robot Face Recognition")

        self.detector = facelib.make_detector()
        self.recognizer = facelib.make_recognizer()
        self.known = facelib.load_known_faces(self.recognizer)

        self.labelled, self.last_recognise = [], 0.0
        self.fps, self.last_frame = 0.0, time.time()
        self.present = None
        self.capture = None  # {"name", "intro", "dir", "start", "saved", "last"} while adding a person

        self._build_ui()
        self.refresh_people()

        self.picam2 = facelib.start_camera()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.process_frame)
        self.timer.start(1)

    # ---------- layout ----------
    def _build_ui(self):
        self.video = QLabel("Starting camera…")
        self.video.setAlignment(Qt.AlignCenter)
        self.video.setMinimumSize(640, 480)
        self.video.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.video.setStyleSheet("background:#111; color:#aaa;")

        self.status = QLabel("")

        left = QVBoxLayout()
        left.addWidget(self.video, 1)
        left.addWidget(self.status)

        # Who is in view right now
        here_box = QGroupBox("Who's here")
        self.here = QLabel("Nobody in view")
        self.here.setWordWrap(True)
        self.here.setTextFormat(Qt.RichText)
        self.here.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.here.setMinimumHeight(70)
        here_layout = QVBoxLayout(here_box)
        here_layout.addWidget(self.here)

        # Add a new person
        add_box = QWidget()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Name, e.g. Shovon")
        self.intro_edit = QPlainTextEdit()
        self.intro_edit.setPlaceholderText("Introduction, e.g. \"Shovon built this robot and loves tea.\"")
        self.intro_edit.setMinimumHeight(90)
        self.capture_btn = QPushButton("Capture face")
        self.capture_btn.clicked.connect(self.start_capture)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.cancel_capture)
        self.cancel_btn.setEnabled(False)
        self.progress = QProgressBar()
        self.progress.setRange(0, CAPTURE_COUNT)
        self.progress.setValue(0)
        self.add_hint = QLabel("Type a name and introduction, then look at the camera and press Capture.")
        self.add_hint.setWordWrap(True)
        buttons = QHBoxLayout()
        buttons.addWidget(self.capture_btn)
        buttons.addWidget(self.cancel_btn)
        add_layout = QVBoxLayout(add_box)
        add_layout.addWidget(QLabel("Name"))
        add_layout.addWidget(self.name_edit)
        add_layout.addWidget(QLabel("Introduction"))
        add_layout.addWidget(self.intro_edit, 1)
        add_layout.addLayout(buttons)
        add_layout.addWidget(self.progress)
        add_layout.addWidget(self.add_hint)
        add_layout.addStretch()

        # Known people
        people_box = QWidget()
        self.people_list = QListWidget()
        self.people_list.currentTextChanged.connect(self.show_person)
        self.person_intro = QPlainTextEdit()
        self.person_intro.setPlaceholderText("Select a person to see or edit their introduction")
        self.person_intro.setFixedHeight(90)
        self.save_intro_btn = QPushButton("Save introduction")
        self.save_intro_btn.clicked.connect(self.save_person_intro)
        self.delete_btn = QPushButton("Delete person")
        self.delete_btn.clicked.connect(self.delete_person)
        person_buttons = QHBoxLayout()
        person_buttons.addWidget(self.save_intro_btn)
        person_buttons.addWidget(self.delete_btn)
        people_layout = QVBoxLayout(people_box)
        people_layout.addWidget(self.people_list)
        people_layout.addWidget(self.person_intro)
        people_layout.addLayout(person_buttons)
        self.people_hint = QLabel("")
        self.people_hint.setWordWrap(True)
        people_layout.addWidget(self.people_hint)

        self.tabs = QTabWidget()
        self.tabs.addTab(add_box, "Add a new person")
        self.tabs.addTab(people_box, "Known people")

        right = QVBoxLayout()
        right.addWidget(here_box)
        right.addWidget(self.tabs, 1)
        right_widget = QWidget()
        right_widget.setLayout(right)
        right_widget.setFixedWidth(340)

        root = QHBoxLayout()
        root.addLayout(left, 1)
        root.addWidget(right_widget)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)

    # ---------- camera loop ----------
    def process_frame(self):
        frame = facelib.read_frame(self.picam2, self.rotate)
        faces = facelib.detect(self.detector, frame, DETECT_SCALE)

        if self.capture is not None:
            self.capture_step(frame, faces)
            display_labels = [None] * len(faces)
        else:
            display_labels = self.recognise(frame, faces)

        for f, label in zip(faces, display_labels):
            x, y, w, h = f[:4].astype(int)
            if label is None:
                color, text = (0, 200, 255), "capturing"
            else:
                name, score = label
                color = (0, 255, 0) if name != "Unknown" else (0, 0, 255)
                text = f"{name} ({score:.2f})"
            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
            cv2.putText(frame, text, (x, max(y - 8, 15)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        self.update_here([l for l in display_labels if l is not None])
        self.show_frame(frame)

        now = time.time()
        self.fps = 0.9 * self.fps + 0.1 / max(now - self.last_frame, 1e-6)
        self.last_frame = now
        people = len({name for name, _ in self.known})
        self.status.setText(f"{self.fps:.1f} fps   ·   {len(faces)} face(s) in view   ·   {people} known people")

    def recognise(self, frame, faces):
        recognise_now = time.time() - self.last_recognise > RECOGNISE_EVERY
        labels, new_labelled = [], []
        for f in faces:
            label = None if recognise_now else facelib.nearest_label(f, self.labelled)
            if label is None:
                feature = self.recognizer.feature(self.recognizer.alignCrop(frame, f))
                label = facelib.identify(self.recognizer, self.known, feature)
            labels.append(label)
            new_labelled.append(((f[0] + f[2] / 2, f[1] + f[3] / 2), label))
        self.labelled = new_labelled
        if recognise_now:
            self.last_recognise = time.time()
        return labels

    def show_frame(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        image = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(image).scaled(self.video.size(), Qt.KeepAspectRatio, Qt.FastTransformation)
        self.video.setPixmap(pixmap)

    def update_here(self, labels):
        if self.capture is not None:
            present = ("capture",)
        else:
            present = tuple(sorted({name for name, _ in labels}))
        if present == self.present:
            return
        self.present = present
        if self.capture is not None:
            self.here.setText("<i>Adding a new person…</i>")
        elif not present:
            self.here.setText("Nobody in view")
        else:
            parts = []
            for name in present:
                if name == "Unknown":
                    parts.append("<b style='color:#c0392b'>Unknown person</b>")
                else:
                    intro = facelib.load_introduction(name) or "<i>No introduction yet.</i>"
                    if not intro.startswith("<i>"):
                        intro = html.escape(intro).replace("\n", "<br>")
                    parts.append(f"<b style='color:#1e8449'>{html.escape(name)}</b><br>{intro}")
            self.here.setText("<br><br>".join(parts))

    # ---------- adding a person ----------
    def start_capture(self):
        name = self.name_edit.text().strip()
        intro = self.intro_edit.toPlainText().strip()
        if not facelib.valid_name(name):
            QMessageBox.warning(self, "Name needed", "Please type a name first (no slashes).")
            return
        person_dir = facelib.FACES_DIR / name
        start = len(list(person_dir.glob("*.jpg"))) if person_dir.is_dir() else 0
        if start:
            answer = QMessageBox.question(
                self, "Already known",
                f"{name} is already saved. Add more photos of them (and update the introduction if you typed one)?")
            if answer != QMessageBox.Yes:
                return
        person_dir.mkdir(parents=True, exist_ok=True)
        self.capture = {"name": name, "intro": intro, "dir": person_dir,
                        "start": start, "saved": 0, "last": 0.0}
        self.progress.setValue(0)
        self.add_hint.setText(f"Look at the camera, {name}, and turn your head slightly…")
        self.set_capture_controls(True)

    def capture_step(self, frame, faces):
        c = self.capture
        if len(faces) != 1:
            self.add_hint.setText("Need exactly one face in view…")
            return
        if time.time() - c["last"] < CAPTURE_GAP:
            return
        crop = self.recognizer.alignCrop(frame, faces[0])
        cv2.imwrite(str(c["dir"] / f"{c['start'] + c['saved']:03d}.jpg"), crop)
        self.known.append((c["name"], self.recognizer.feature(crop)))
        c["saved"] += 1
        c["last"] = time.time()
        self.progress.setValue(c["saved"])
        self.add_hint.setText(f"Captured {c['saved']}/{CAPTURE_COUNT} — keep looking at the camera…")
        if c["saved"] >= CAPTURE_COUNT:
            self.finish_capture()

    def finish_capture(self):
        c = self.capture
        if c["intro"] or not (c["dir"] / "info.json").exists():
            facelib.save_introduction(c["name"], c["intro"])
        self.capture = None
        self.set_capture_controls(False)
        self.add_hint.setText(f"Saved {c['name']}. They should now be recognised.")
        self.name_edit.clear()
        self.intro_edit.clear()
        self.refresh_people(select=c["name"])

    def cancel_capture(self):
        c = self.capture
        if c is None:
            return
        self.capture = None
        self.set_capture_controls(False)
        if c["saved"] and c["start"] == 0:
            # Nothing was saved before this attempt, so drop the partial person entirely.
            shutil.rmtree(c["dir"], ignore_errors=True)
            self.known = [(n, f) for n, f in self.known if n != c["name"]]
            self.add_hint.setText("Cancelled. Nothing was saved.")
        else:
            self.add_hint.setText(f"Cancelled. Kept {c['saved']} new photo(s).")
        self.progress.setValue(0)
        self.refresh_people()

    def set_capture_controls(self, capturing):
        self.capture_btn.setEnabled(not capturing)
        self.cancel_btn.setEnabled(capturing)
        self.name_edit.setEnabled(not capturing)
        self.intro_edit.setEnabled(not capturing)
        self.present = None  # force the "Who's here" panel to redraw

    # ---------- known people ----------
    def refresh_people(self, select=None):
        current = select or (self.people_list.currentItem().text() if self.people_list.currentItem() else None)
        names = sorted({name for name, _ in self.known})
        self.people_list.blockSignals(True)
        self.people_list.clear()
        self.people_list.addItems(names)
        self.people_list.blockSignals(False)
        if current in names:
            self.people_list.setCurrentRow(names.index(current))
        else:
            self.show_person(None)

    def show_person(self, name):
        has_person = bool(name)
        self.person_intro.setPlainText(facelib.load_introduction(name) if has_person else "")
        self.person_intro.setEnabled(has_person)
        self.save_intro_btn.setEnabled(has_person)
        self.delete_btn.setEnabled(has_person)

    def selected_person(self):
        item = self.people_list.currentItem()
        return item.text() if item else None

    def save_person_intro(self):
        name = self.selected_person()
        if name:
            facelib.save_introduction(name, self.person_intro.toPlainText().strip())
            self.present = None
            self.people_hint.setText(f"Updated {name}'s introduction.")

    def delete_person(self):
        name = self.selected_person()
        if not name:
            return
        answer = QMessageBox.question(self, "Delete person",
                                      f"Delete {name} and all their saved face photos?")
        if answer != QMessageBox.Yes:
            return
        person_dir = facelib.FACES_DIR / name
        if person_dir.parent == facelib.FACES_DIR:
            shutil.rmtree(person_dir, ignore_errors=True)
        self.known = [(n, f) for n, f in self.known if n != name]
        self.present = None
        self.refresh_people()

    def closeEvent(self, event):
        self.timer.stop()
        self.picam2.stop()
        super().closeEvent(event)


def main():
    parser = argparse.ArgumentParser(description="Robot face recognition app")
    parser.add_argument("--rotate", type=int, default=0, choices=facelib.ROTATIONS,
                        help="rotate the image clockwise by this many degrees")
    args = parser.parse_args()

    facelib.setup_display()
    app = QApplication(sys.argv)
    app.setFont(QFont(app.font().family(), 11))
    window = FaceApp(args.rotate)
    window.showMaximized()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
