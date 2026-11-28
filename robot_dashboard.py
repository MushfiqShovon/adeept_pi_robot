#!/usr/bin/env python3
"""Robot dashboard: camera with face recognition, ultrasonic radar and line-sensor status in one window.

Usage:  python3 ~/robot/robot_dashboard.py [--rotate 0|90|180|270]
"""
import argparse
import math
import shutil
import sys
import time
import warnings

import cv2
from gpiozero import DistanceSensor, InputDevice
from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
    QSizePolicy, QVBoxLayout, QWidget,
)

import facelib

warnings.filterwarnings("ignore", module="gpiozero")  # software-timed ultrasonic warning

# Robot wiring (BCM numbering)
ULTRASONIC_TRIGGER, ULTRASONIC_ECHO = 11, 8
LINE_PINS = (("Left", 20), ("Middle", 16), ("Right", 19))

RADAR_RANGE = 2.0         # metres shown on the radar (sensor maximum)
RADAR_BEAM = 30           # degrees: HC-SR04 style sensors see roughly a 30° cone
NEAR_WARNING = 0.20       # metres: draw the reading in red when closer than this
DETECT_SCALE = 0.5        # detect faces on a half-size frame for speed
RECOGNISE_EVERY = 0.5     # seconds between (slow) recognition passes
CAPTURE_COUNT = 10        # photos saved per new person
CAPTURE_GAP = 0.5         # seconds between saved photos

# Colour theme (blue first)
BLUE = "#2f8bff"
BLUE_LIGHT = "#5cb8ff"
BLUE_DEEP = "#1a5fd6"
CYAN = "#38e1ff"
NAVY = "#07111f"
CARD = "#0d1b30"
BORDER = "#1b3358"
TEXT = "#e8f0ff"
MUTED = "#7f97bd"
DANGER = "#ff5c7a"
FONT = "Piboto"
# Face box colours for OpenCV (BGR)
BOX_KNOWN = (255, 139, 47)      # blue
BOX_UNKNOWN = (122, 92, 255)    # red-pink
BOX_CAPTURE = (255, 225, 56)    # cyan

STYLE = f"""
QWidget {{ color: {TEXT}; font-family: "{FONT}"; }}
QMainWindow, QDialog, QMessageBox {{ background: {NAVY}; }}
QWidget#root {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0a1a33, stop:0.6 {NAVY}, stop:1 #050b16);
}}
QFrame#card {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #10223d, stop:1 {CARD});
    border: 1px solid {BORDER}; border-radius: 14px;
}}
QFrame#accent {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {CYAN}, stop:1 {BLUE}); border-radius: 2px; }}
QLabel#cardTitle {{ color: {BLUE_LIGHT}; font-size: 12px; font-weight: bold; letter-spacing: 2px; }}
QLabel#logo {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {CYAN}, stop:1 {BLUE_DEEP});
    color: white; border-radius: 22px; font-weight: bold; font-size: 22px;
}}
QLabel#title {{ color: {BLUE_LIGHT}; font-size: 26px; font-weight: bold; letter-spacing: 1px; }}
QLabel#subtitle {{ color: {MUTED}; font-size: 13px; }}
QLabel#chip {{
    background: rgba(47, 139, 255, 0.12); border: 1px solid rgba(92, 184, 255, 0.35);
    border-radius: 14px; padding: 5px 14px; color: {TEXT}; font-size: 13px;
}}
QLabel#live {{
    background: rgba(255, 92, 122, 0.15); border: 1px solid rgba(255, 92, 122, 0.5);
    border-radius: 10px; padding: 2px 10px; color: {DANGER}; font-size: 11px; font-weight: bold; letter-spacing: 1px;
}}
QLabel#video {{ background: #03080f; border-radius: 10px; color: {MUTED}; }}
QLabel#empty {{ color: {MUTED}; font-style: italic; }}
QFrame#person {{ background: rgba(47, 139, 255, 0.08); border: 1px solid {BORDER}; border-radius: 10px; }}
QLabel#personName {{ color: {BLUE_LIGHT}; font-size: 15px; font-weight: bold; }}
QLabel#personNameUnknown {{ color: {DANGER}; font-size: 15px; font-weight: bold; }}
QLabel#personIntro {{ color: {TEXT}; font-size: 13px; }}
QPushButton {{
    background: {CARD}; color: {TEXT}; border: 1px solid {BORDER};
    border-radius: 10px; padding: 9px 16px; font-size: 13px;
}}
QPushButton:hover {{ border-color: {BLUE}; }}
QPushButton#primary {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {BLUE_DEEP}, stop:1 {BLUE});
    border: none; color: white; font-weight: bold; font-size: 15px; letter-spacing: 1px;
}}
QPushButton#primary:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {BLUE}, stop:1 {CYAN}); }}
QPushButton#primary:disabled {{ background: #12233d; color: #4a6390; border: 1px solid {BORDER}; }}
QPushButton:disabled {{ color: #4a6390; }}
QLineEdit, QPlainTextEdit {{
    background: #050d1a; border: 1px solid {BORDER}; border-radius: 8px; padding: 8px;
    color: {TEXT}; font-size: 14px; selection-background-color: {BLUE};
}}
QLineEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {BLUE}; }}
QDialog QLabel {{ color: {MUTED}; font-size: 13px; }}
QDialog QLabel#dialogTitle {{ color: {BLUE_LIGHT}; font-size: 20px; font-weight: bold; }}
QProgressBar {{
    background: #050d1a; border: 1px solid {BORDER}; border-radius: 8px;
    text-align: center; color: {TEXT}; min-height: 18px;
}}
QProgressBar::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {BLUE_DEEP}, stop:1 {CYAN}); border-radius: 7px;
}}
QToolTip {{ background: {CARD}; color: {TEXT}; border: 1px solid {BLUE}; padding: 4px; }}
QMessageBox QLabel {{ color: {TEXT}; }}
"""


def make_card(title, content, extra=None):
    """A rounded panel with a blue accent bar and a spaced-out title, wrapping a widget or layout."""
    card = QFrame()
    card.setObjectName("card")
    accent = QFrame()
    accent.setObjectName("accent")
    accent.setFixedSize(4, 16)
    label = QLabel(title.upper())
    label.setObjectName("cardTitle")
    head = QHBoxLayout()
    head.setSpacing(8)
    head.addWidget(accent)
    head.addWidget(label)
    head.addStretch()
    if extra is not None:
        head.addWidget(extra)
    body = QVBoxLayout(card)
    body.setContentsMargins(14, 12, 14, 14)
    body.setSpacing(10)
    body.addLayout(head)
    if isinstance(content, QWidget):
        body.addWidget(content, 1)
    else:
        body.addLayout(content, 1)
    return card


def person_card(name, intro):
    """One row in "Who's here": round initial avatar, name, and introduction."""
    unknown = name == "Unknown"
    row = QFrame()
    row.setObjectName("person")
    avatar = QLabel("?" if unknown else name[:1].upper())
    avatar.setFixedSize(40, 40)
    avatar.setAlignment(Qt.AlignCenter)
    start, end = (DANGER, "#c2185b") if unknown else (CYAN, BLUE_DEEP)
    avatar.setStyleSheet(
        f"background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {start}, stop:1 {end});"
        "color: white; border-radius: 20px; font-size: 17px; font-weight: bold;")
    title = QLabel("Unknown person" if unknown else name)
    title.setObjectName("personNameUnknown" if unknown else "personName")
    text = QLabel(intro)
    text.setObjectName("personIntro")
    text.setWordWrap(True)
    words = QVBoxLayout()
    words.setSpacing(2)
    words.addWidget(title)
    words.addWidget(text)
    layout = QHBoxLayout(row)
    layout.setContentsMargins(10, 8, 10, 8)
    layout.setSpacing(12)
    layout.addWidget(avatar, 0, Qt.AlignTop)
    layout.addLayout(words, 1)
    return row


def draw_face_box(frame, x, y, w, h, color, text):
    """Draw a face box with corner accents and a filled name tag above it."""
    cv2.rectangle(frame, (x, y), (x + w, y + h), color, 1)
    corner = max(10, w // 5)
    for (px, py, dx, dy) in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
        cv2.line(frame, (px, py), (px + dx * corner, py), color, 3)
        cv2.line(frame, (px, py), (px, py + dy * corner), color, 3)
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
    top = max(y - th - 10, 0)
    cv2.rectangle(frame, (x, top), (x + tw + 10, top + th + 8), color, -1)
    cv2.putText(frame, text, (x + 5, top + th + 3), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (20, 10, 5), 1, cv2.LINE_AA)


class RadarWidget(QWidget):
    """Half-circle radar showing what the fixed, forward-facing ultrasonic sensor sees."""

    def __init__(self):
        super().__init__()
        self.distance = None  # metres, or None when nothing is in range
        self.history = []     # recent (time, distance) readings, drawn as fading echoes
        self.setMinimumHeight(140)

    def set_distance(self, distance):
        now = time.time()
        self.distance = distance
        if distance is not None:
            self.history.append((now, distance))
        self.history = [(t, d) for t, d in self.history if now - t < 1.5]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#050b16"))
        p.drawRoundedRect(QRectF(self.rect()), 8, 8)

        margin = 10
        radius = min(self.width() / 2 - margin, self.height() - 2 * margin - 14)
        cx, cy = self.width() / 2, self.height() - margin - 14
        accent, dim = QColor(BLUE_LIGHT), QColor(45, 140, 255, 80)

        def point(dist, angle_deg):
            r = dist / RADAR_RANGE * radius
            a = math.radians(angle_deg)
            return QPointF(cx + r * math.cos(a), cy - r * math.sin(a))

        # Range rings every 0.5 m, plus angle spokes
        p.setPen(QPen(dim, 1))
        p.setFont(QFont(self.font().family(), 8))
        rings = int(RADAR_RANGE / 0.5)
        for i in range(1, rings + 1):
            r = radius * i / rings
            p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), 0, 180 * 16)
            if radius / rings > 45 or i % 2 == 0:  # skip every other label when the radar is small
                p.drawText(QPointF(cx + r - 22, cy + 13), f"{i * 0.5:g} m")
        for angle in range(0, 181, 30):
            p.drawLine(QPointF(cx, cy), point(RADAR_RANGE, angle))

        # Sensor beam (straight ahead)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(45, 140, 255, 45))
        beam = QRectF(cx - radius, cy - radius, 2 * radius, 2 * radius)
        p.drawPie(beam, int((90 - RADAR_BEAM / 2) * 16), int(RADAR_BEAM * 16))

        # Fading echoes, then the current reading as a bright arc across the beam
        now = time.time()
        for t, d in self.history[:-1]:
            alpha = max(0, int(140 * (1 - (now - t) / 1.5)))
            self._draw_echo(p, cx, cy, radius, d, QColor(108, 196, 255, alpha), 2)
        near = self.distance is not None and self.distance < NEAR_WARNING
        if self.distance is not None:
            self._draw_echo(p, cx, cy, radius, self.distance, QColor(DANGER) if near else accent, 4)

        # Sensor position
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(BLUE))
        p.drawEllipse(QPointF(cx, cy), 5, 5)

        # Readout
        p.setPen(QColor(DANGER) if near else accent)
        p.setFont(QFont(self.font().family(), 15, QFont.Bold))
        text = "—" if self.distance is None else f"{self.distance * 100:.0f} cm"
        p.drawText(QRectF(0, 4, self.width() - 10, 24), Qt.AlignRight, text)
        p.setPen(QColor(MUTED))
        p.setFont(QFont(self.font().family(), 9))
        caption = "TOO CLOSE" if near else ("nothing in range" if self.distance is None else "distance ahead")
        p.drawText(QRectF(0, 28, self.width() - 10, 16), Qt.AlignRight, caption)
        p.end()

    @staticmethod
    def _draw_echo(p, cx, cy, radius, dist, color, width):
        r = dist / RADAR_RANGE * radius
        p.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r),
                  int((90 - RADAR_BEAM / 2) * 16), int(RADAR_BEAM * 16))


class LineSensorWidget(QWidget):
    """Three lamps for the left / middle / right line-tracking sensors."""

    def __init__(self):
        super().__init__()
        self.lamps = []
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        for name, pin in LINE_PINS:
            lamp = QLabel(f"{name}\n–")
            lamp.setAlignment(Qt.AlignCenter)
            lamp.setMinimumHeight(42)
            row.addWidget(lamp)
            self.lamps.append(lamp)

    def set_values(self, values):
        for (name, _), lamp, value in zip(LINE_PINS, self.lamps, values):
            if value:   # no reflection: dark line (or nothing underneath)
                lamp.setText(f"{name.upper()}\n● LINE")
                lamp.setStyleSheet(
                    f"background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {CYAN}, stop:1 {BLUE_DEEP});"
                    "color: white; border: none; border-radius: 10px; font-weight: bold; font-size: 13px;")
            else:       # reflection: light surface
                lamp.setText(f"{name.upper()}\n○ surface")
                lamp.setStyleSheet(
                    f"background: #050d1a; color: {MUTED}; border: 1px solid {BORDER}; border-radius: 10px; font-size: 13px;")


class EnrollDialog(QDialog):
    """Small window for adding the unknown person in view."""

    def __init__(self, dashboard):
        super().__init__(dashboard)
        self.dashboard = dashboard
        self.setWindowTitle("Add a new person")
        self.setMinimumWidth(420)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Name, e.g. Shovon")
        self.intro_edit = QPlainTextEdit()
        self.intro_edit.setPlaceholderText("Introduction, e.g. \"Shovon built this robot and loves tea.\"")
        self.intro_edit.setMinimumHeight(90)
        self.capture_btn = QPushButton("Capture face")
        self.capture_btn.setObjectName("primary")
        self.capture_btn.setDefault(True)
        self.capture_btn.clicked.connect(self.start)
        self.close_btn = QPushButton("Cancel")
        self.close_btn.clicked.connect(self.reject)
        self.progress = QProgressBar()
        self.progress.setRange(0, CAPTURE_COUNT)
        self.progress.setValue(0)
        self.hint = QLabel("Type a name and introduction, then press Capture while the new person looks at the camera.")
        self.hint.setWordWrap(True)

        buttons = QHBoxLayout()
        buttons.addWidget(self.capture_btn)
        buttons.addWidget(self.close_btn)
        heading = QLabel("Add a new person")
        heading.setObjectName("dialogTitle")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(8)
        layout.addWidget(heading)
        layout.addWidget(QLabel("Name"))
        layout.addWidget(self.name_edit)
        layout.addWidget(QLabel("Introduction"))
        layout.addWidget(self.intro_edit, 1)
        layout.addLayout(buttons)
        layout.addWidget(self.progress)
        layout.addWidget(self.hint)

    def start(self):
        name = self.name_edit.text().strip()
        if not facelib.valid_name(name):
            QMessageBox.warning(self, "Name needed", "Please type a name first (no slashes).")
            return
        if (facelib.FACES_DIR / name).is_dir():
            answer = QMessageBox.question(
                self, "Already known",
                f"{name} is already saved. Add these photos to {name} (and update the introduction if you typed one)?")
            if answer != QMessageBox.Yes:
                return
        self.dashboard.start_capture(name, self.intro_edit.toPlainText().strip())
        self.name_edit.setEnabled(False)
        self.intro_edit.setEnabled(False)
        self.capture_btn.setEnabled(False)
        self.hint.setText(f"Look at the camera, {name}, and turn your head slightly…")

    def update_progress(self, saved, message):
        self.progress.setValue(saved)
        self.hint.setText(message)

    def finished_ok(self, name):
        self.progress.setValue(CAPTURE_COUNT)
        self.hint.setText(f"Saved {name}. They will now be recognised.")
        self.close_btn.setText("Close")
        QTimer.singleShot(1500, self.accept)

    def reject(self):
        self.dashboard.cancel_capture()
        super().reject()


class Dashboard(QMainWindow):
    def __init__(self, rotate):
        super().__init__()
        self.rotate = rotate
        self.setWindowTitle("Robot Dashboard")

        self.detector = facelib.make_detector()
        self.recognizer = facelib.make_recognizer()
        self.known = facelib.load_known_faces(self.recognizer)
        self.labelled, self.last_recognise = [], 0.0
        self.fps, self.last_frame = 0.0, time.time()
        self.present = None
        self.capture = None   # {"name", "intro", "dir", "start", "saved", "last"} while adding a person
        self.dialog = None

        self.ultrasonic = DistanceSensor(echo=ULTRASONIC_ECHO, trigger=ULTRASONIC_TRIGGER,
                                         max_distance=RADAR_RANGE)
        self.line_sensors = [InputDevice(pin, pull_up=None, active_state=True) for _, pin in LINE_PINS]

        self._build_ui()

        self.picam2 = facelib.start_camera()
        self.camera_timer = QTimer(self)
        self.camera_timer.timeout.connect(self.process_frame)
        self.camera_timer.start(1)
        self.sensor_timer = QTimer(self)
        self.sensor_timer.timeout.connect(self.read_sensors)
        self.sensor_timer.start(100)

    # ---------- layout ----------
    def _build_ui(self):
        # Header: logo badge and blue title on the left, live status chips on the right
        logo = QLabel("◉")
        logo.setObjectName("logo")
        logo.setFixedSize(44, 44)
        logo.setAlignment(Qt.AlignCenter)
        title = QLabel("Robot Dashboard")
        title.setObjectName("title")
        subtitle = QLabel("Vision, face recognition & sensors")
        subtitle.setObjectName("subtitle")
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(title)
        titles.addWidget(subtitle)
        self.faces_chip = QLabel()
        self.people_chip = QLabel()
        self.fps_chip = QLabel()
        header = QHBoxLayout()
        header.setSpacing(12)
        header.addWidget(logo)
        header.addLayout(titles)
        header.addStretch()
        for chip in (self.faces_chip, self.people_chip, self.fps_chip):
            chip.setObjectName("chip")
            chip.setTextFormat(Qt.RichText)
            header.addWidget(chip)
        self.set_chips(0, 0, 0.0)

        self.video = QLabel("Starting camera…")
        self.video.setObjectName("video")
        self.video.setAlignment(Qt.AlignCenter)
        self.video.setMinimumSize(420, 300)
        self.video.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        live = QLabel("● LIVE")
        live.setObjectName("live")
        camera_card = make_card("Live camera", self.video, live)

        self.radar = RadarWidget()
        self.line_widget = LineSensorWidget()

        self.here_list = QVBoxLayout()
        self.here_list.setSpacing(8)
        here_body = QVBoxLayout()
        here_body.addLayout(self.here_list)
        here_body.addStretch()

        self.add_btn = QPushButton("＋   ADD NEW PERSON")
        self.add_btn.setObjectName("primary")
        self.add_btn.setMinimumHeight(42)
        self.add_btn.setEnabled(False)
        self.add_btn.setToolTip("Enabled when an unknown face is in view")
        self.add_btn.clicked.connect(self.open_enroll_dialog)

        right = QVBoxLayout()
        right.setSpacing(12)
        right.addWidget(make_card("Ultrasonic radar", self.radar))
        right.addWidget(make_card("Line sensors", self.line_widget))
        right.addWidget(make_card("Who's here", here_body), 1)
        right.addWidget(self.add_btn)

        columns = QHBoxLayout()
        columns.setSpacing(14)
        columns.addWidget(camera_card, 1)
        right_widget = QWidget()
        right_widget.setLayout(right)
        right_widget.setFixedWidth(390)
        right.setContentsMargins(0, 0, 0, 0)
        columns.addWidget(right_widget)

        root = QVBoxLayout()
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(12)
        root.addLayout(header)
        root.addLayout(columns, 1)
        central = QWidget()
        central.setObjectName("root")
        central.setLayout(root)
        self.setCentralWidget(central)

    def set_chips(self, faces, people, fps):
        def chip(color, value, label):
            return f"<span style='color:{color}'>●</span>&nbsp; <b>{value}</b>&nbsp;<span style='color:{MUTED}'>{label}</span>"
        self.faces_chip.setText(chip(CYAN, faces, "in view"))
        self.people_chip.setText(chip(BLUE_LIGHT, people, "known"))
        self.fps_chip.setText(chip(BLUE, f"{fps:.1f}", "fps"))

    # ---------- sensors ----------
    def read_sensors(self):
        distance = self.ultrasonic.distance
        self.radar.set_distance(None if distance >= RADAR_RANGE * 0.99 else distance)
        self.line_widget.set_values([s.value for s in self.line_sensors])

    # ---------- camera ----------
    def process_frame(self):
        frame = facelib.read_frame(self.picam2, self.rotate)
        faces = facelib.detect(self.detector, frame, DETECT_SCALE)
        labels = self.recognise(frame, faces)

        if self.capture is not None:
            self.capture_step(frame, faces, labels)

        for f, (name, score) in zip(faces, labels):
            x, y, w, h = f[:4].astype(int)
            if self.capture is not None and name in ("Unknown", self.capture["name"]):
                color, text = BOX_CAPTURE, "capturing..."
            elif name == "Unknown":
                color, text = BOX_UNKNOWN, f"Unknown {score:.2f}"
            else:
                color, text = BOX_KNOWN, f"{name} {score:.2f}"
            draw_face_box(frame, x, y, w, h, color, text)

        names = {name for name, _ in labels}
        self.add_btn.setEnabled("Unknown" in names and self.dialog is None)
        self.update_here(names)
        self.show_frame(frame)

        now = time.time()
        self.fps = 0.9 * self.fps + 0.1 / max(now - self.last_frame, 1e-6)
        self.last_frame = now
        people = len({name for name, _ in self.known})
        self.set_chips(len(faces), people, self.fps)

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
        self.video.setPixmap(QPixmap.fromImage(image).scaled(
            self.video.size(), Qt.KeepAspectRatio, Qt.FastTransformation))

    def update_here(self, names):
        present = tuple(sorted(names))
        if present == self.present:
            return
        self.present = present
        while self.here_list.count():
            self.here_list.takeAt(0).widget().deleteLater()
        if not present:
            empty = QLabel("Nobody in view")
            empty.setObjectName("empty")
            self.here_list.addWidget(empty)
            return
        for name in present:
            if name == "Unknown":
                intro = "Not recognised yet. Press Add new person to introduce them."
            else:
                intro = facelib.load_introduction(name) or "No introduction yet."
            self.here_list.addWidget(person_card(name, intro))

    # ---------- adding a person ----------
    def open_enroll_dialog(self):
        self.dialog = EnrollDialog(self)
        self.dialog.finished.connect(self.enroll_dialog_closed)
        self.add_btn.setEnabled(False)
        self.dialog.show()

    def enroll_dialog_closed(self):
        self.dialog = None
        self.present = None  # refresh "Who's here" with any new introduction

    def start_capture(self, name, intro):
        person_dir = facelib.FACES_DIR / name
        start = len(list(person_dir.glob("*.jpg"))) if person_dir.is_dir() else 0
        person_dir.mkdir(parents=True, exist_ok=True)
        self.capture = {"name": name, "intro": intro, "dir": person_dir,
                        "start": start, "saved": 0, "last": 0.0}

    def capture_step(self, frame, faces, labels):
        c = self.capture
        # The person being added starts as "Unknown" and becomes c["name"] once photos are saved.
        targets = [f for f, (name, _) in zip(faces, labels) if name in ("Unknown", c["name"])]
        if len(targets) != 1:
            msg = "Waiting for the new person's face…" if not targets else "Only one unknown face at a time, please…"
            self.dialog.update_progress(c["saved"], msg)
            return
        if time.time() - c["last"] < CAPTURE_GAP:
            return
        crop = self.recognizer.alignCrop(frame, targets[0])
        cv2.imwrite(str(c["dir"] / f"{c['start'] + c['saved']:03d}.jpg"), crop)
        self.known.append((c["name"], self.recognizer.feature(crop)))
        c["saved"] += 1
        c["last"] = time.time()
        self.dialog.update_progress(c["saved"], f"Captured {c['saved']}/{CAPTURE_COUNT} – keep looking at the camera…")
        if c["saved"] >= CAPTURE_COUNT:
            if c["intro"] or not (c["dir"] / "info.json").exists():
                facelib.save_introduction(c["name"], c["intro"])
            self.capture = None
            self.labelled, self.last_recognise = [], 0.0  # re-recognise everyone straight away
            self.dialog.finished_ok(c["name"])

    def cancel_capture(self):
        c = self.capture
        if c is None:
            return
        self.capture = None
        if c["start"] == 0:
            # Nothing was saved before this attempt, so drop the partial person entirely.
            shutil.rmtree(c["dir"], ignore_errors=True)
        self.known = [(n, f) for n, f in self.known if n != c["name"]]
        if c["start"]:
            self.known = facelib.load_known_faces(self.recognizer)
        self.labelled, self.last_recognise = [], 0.0

    def closeEvent(self, event):
        self.camera_timer.stop()
        self.sensor_timer.stop()
        self.picam2.stop()
        self.ultrasonic.close()
        for s in self.line_sensors:
            s.close()
        super().closeEvent(event)


def main():
    parser = argparse.ArgumentParser(description="Robot dashboard")
    parser.add_argument("--rotate", type=int, default=0, choices=facelib.ROTATIONS,
                        help="rotate the camera image clockwise by this many degrees")
    args = parser.parse_args()

    facelib.setup_display()
    app = QApplication(sys.argv)
    app.setFont(QFont(FONT, 11))
    app.setStyleSheet(STYLE)
    window = Dashboard(args.rotate)
    # Fill the screen; Wayfire sometimes ignores a plain maximise request at start-up.
    window.setGeometry(app.primaryScreen().availableGeometry())
    window.showMaximized()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
