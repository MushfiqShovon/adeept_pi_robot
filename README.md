# Adeept Pi Robot — Robot Dashboard

A Raspberry Pi dashboard for the **Adeept AWR 4WD smart robot car** that brings everything onto one screen:

- **Live camera** with real-time **face recognition** (known people in blue, unknown in red)
- **Ultrasonic radar** showing the distance ahead, with a warning when something is too close
- **Line-tracking sensor** status (left / middle / right)
- **Who's here** panel showing each recognised person's introduction
- **Add new person** button that lights up when an unknown face is in view, letting you save their face with a name and introduction
- **Headlights** on/off button
- **Face tracking**: pick a person and the camera tilt servo keeps their face vertically centred, while the robot turns on its wheels to keep them horizontally centred

Everything runs locally on the Pi — no cloud services, and face data never leaves the device.

## Hardware

| Part | Details |
|---|---|
| Robot kit | [Adeept AWR 4WD Smart Robot Car Kit](https://www.adeept.com/awr_p0122.html) (four-wheel drive) |
| Raspberry Pi | Tested on a Raspberry Pi 4 Model B (2 GB), Raspberry Pi OS Bookworm (64-bit) |
| Camera | Raspberry Pi camera on the CSI port (tested with an OV5647 / Camera v1.3) |
| Ultrasonic sensor | HC-SR04 style, trigger on GPIO 11, echo on GPIO 8 |
| Line-tracking sensor | 3-channel, left GPIO 20, middle GPIO 16, right GPIO 19 |
| Camera tilt servo | On the PCA9685 (I²C `0x40`). Safe range **320 (fully up) – 520 (fully down)** in PCA9685 ticks at 50 Hz; enforced in `camera_tilt.py` |
| Headlights | WS2812 RGB LED modules, data on GPIO 12 (driven with `rpi_ws281x`, needs root) |
| DC motors (4WD) | Left side: enable GPIO 4, direction GPIO 26/21 · Right side: enable GPIO 17, direction GPIO 27/18 (forward = first direction pin low, second high) |
| Robot HAT | Adeept Robot HAT, original AWR version: PCA9685 servo controller at I²C `0x40`, DC motors driven directly from GPIO |
| Batteries | 2 × 18650 Li-ion cells in the Adeept battery holder |

GPIO numbers are BCM numbering, matching Adeept's [original AWR code](https://github.com/adeept/Adeept_AWR). If your wiring differs, change the constants near the top of `robot_dashboard.py`.

> **Note on HAT versions:** newer AWR kits ship with the **Adeept Robot HAT V3.x** (e.g. V3.2), which uses a different layout: PCA9685 at `0x5F`, an ADS7830 battery monitor at `0x48`, and different sensor pins (see [Adeept_AWR-V3](https://github.com/adeept/Adeept_AWR-V3)). Run `i2cdetect -y 1` to see which one you have — this project was built on the board that shows only `0x40` (and `0x70`).

## Installation

### 1. System packages

```bash
sudo apt update
sudo apt install -y python3-picamera2 python3-opencv opencv-data python3-pyqt5 python3-gpiozero python3-lgpio
# WS2812 headlight LEDs (not packaged for Raspberry Pi OS; installed system-wide so it works under sudo)
sudo pip3 install --break-system-packages rpi_ws281x==5.0.0
```

OpenCV **4.5.4 or newer** is required (Raspberry Pi OS Bookworm ships 4.6).

### 2. Get the code

```bash
git clone https://github.com/MushfiqShovon/adeept_pi_robot.git ~/robot
cd ~/robot
```

### 3. Download the face models

The models are not stored in the repository. Download them from the [OpenCV Model Zoo](https://github.com/opencv/opencv_zoo):

```bash
mkdir -p models
# YuNet face detector (2022 version — the newer 2023 model needs OpenCV 4.8+)
curl -L -o models/face_detection_yunet_2022mar.onnx \
  https://media.githubusercontent.com/media/opencv/opencv_zoo/7e062e54cf5410c09b795ff71b4a255e58498c79/models/face_detection_yunet/face_detection_yunet_2022mar.onnx
# SFace face recogniser
curl -L -o models/face_recognition_sface_2021dec.onnx \
  https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx
```

Check they downloaded correctly (about 340 KB and 37 MB):

```bash
ls -lh models/
```

## Usage

### Robot Dashboard (main app)

```bash
python3 robot_dashboard.py
```

Options: `--rotate 90|180|270` if the camera is mounted sideways or upside down.

**Camera tilt:** use **▲ / ▼** in the camera panel to tilt by hand, or choose a person under **Track** and the camera follows their face up and down to keep it on the centre line. If they leave the frame the camera holds its position. The servo is released when the dashboard closes.

**Headlights:** the **Headlights** button at the top right switches the WS2812 RGB LEDs to white (the button turns yellow) and off. They are switched off when the dashboard closes. Driving WS2812 LEDs needs root, so the dashboard runs `ws_lights.py` through passwordless `sudo`; the rest of the dashboard runs as a normal user.

**Turn robot:** tick this (off by default) and the robot also turns on the spot — left wheels and right wheels in opposite directions — to keep the tracked person horizontally centred. It turns in short bursts (default 7–20 ms, longer when the face is further off-centre) with a pause between bursts (default 0.6 s). The wheels always stop after each burst, and when the person is lost, tracking is switched off, the camera drops out, or the app is closed or killed (Ctrl+C / `systemctl stop`). The robot never drives forwards or backwards. Use battery power (switch on **From Vin**) — on 5 V USB the motors may be too weak to turn the robot.

**Tracking settings (⚙):** the gear button in the camera panel opens a window to adjust turning live: shortest and longest burst (ms), pause between bursts, the no-turn zone around the centre, and motor power. Changes apply immediately and are saved to `settings.json` (not committed). **Reset to defaults** restores 7–20 ms bursts, 0.6 s pause, 15 % zone, 100 % power.

To add someone: when an unknown face appears, press **Add new person**, type a name and an introduction, press **Capture face**, and have them look at the camera while turning their head slightly. Ten photos are taken in about five seconds.

### Other tools

| Script | What it does |
|---|---|
| `face_app.py` | Face recognition app with tabs to add people and to **edit introductions or delete people** |
| `face_enroll.py --name NAME` | Add a person from the command line |
| `face_recognize.py` | Simple face recognition window (no sensors) |
| `face_detect.py` | Face detection only (OpenCV Haar cascade, no recognition) |
| `camera_stream.py` | Streams the camera to a browser at `http://<pi-ip>:8000` |
| `motor_test.py [speed]` | Spins the left, then right wheels forward and backward for 1 s each (lift the robot first) |
| `facelib.py` | Shared code: camera, face detection/recognition, saved-face storage |
| `camera_tilt.py` | Camera tilt servo driver; clamps every position to the 320–520 safe range |
| `motors.py` | Wheel motor driver (turn on the spot, stop, guaranteed-off on exit) |
| `lights.py` | Headlights button logic (calls `ws_lights.py` through `sudo`) |
| `ws_lights.py` | Sets the WS2812 LEDs: `sudo python3 ws_lights.py on\|off\|color R G B` |

Only one program can use the camera at a time — close one before starting another.

### Desktop menu shortcut (optional)

Create `~/.local/share/applications/robot-dashboard.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=Robot Dashboard
Comment=Camera, face recognition, radar and line sensors
Exec=python3 /home/<user>/robot/robot_dashboard.py
Path=/home/<user>/robot
Icon=camera-photo
Terminal=false
Categories=Utility;
```

It then appears under **Accessories → Robot Dashboard**.

## How it works

- **Face detection:** [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet), run on a half-size frame for speed.
- **Face recognition:** [SFace](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) turns each face into a 128-number feature vector, compared with saved faces by cosine similarity. A score of **0.363 or more** counts as a match.
- Recognition runs about twice a second; between passes, names follow their faces by position. This keeps the dashboard at roughly 6–9 fps on a Pi 4.
- **Ultrasonic radar:** the sensor faces forward and does not sweep, so the radar shows the reading inside a ~30° beam straight ahead, up to 2 m. Readings under 20 cm turn red.
- **Line sensors:** `LINE` means no reflection (dark line, or nothing underneath); `surface` means a light, reflective floor.

## Saved face data

People are stored in `faces/<name>/`:

- `000.jpg` … `009.jpg` — aligned face crops
- `info.json` — name and introduction

This folder is excluded by `.gitignore` so personal photos are never pushed to GitHub. Only add people who have agreed to it. To remove someone, use **Delete person** in `face_app.py` or delete their folder.

## Project structure

```
robot/
├── robot_dashboard.py   # main all-in-one dashboard
├── face_app.py          # face recognition + people management
├── face_enroll.py       # command-line enrolment
├── face_recognize.py    # simple recognition window
├── face_detect.py       # detection-only demo
├── camera_stream.py     # browser MJPEG stream
├── facelib.py           # shared helpers
├── camera_tilt.py       # tilt servo (range-limited)
├── motors.py            # wheel motors
├── lights.py            # headlights (dashboard side)
├── ws_lights.py         # WS2812 LED helper (runs as root)
├── motor_test.py        # wheel motor test
├── models/              # ONNX models (downloaded, not committed)
└── faces/               # saved people (local only, not committed)
```

## Troubleshooting

- **Camera busy / "failed to acquire camera":** another program is using it. Close it, or run `pkill -f robot_dashboard.py`.
- **`QStandardPaths: wrong permissions on runtime directory`:** harmless warning, can be ignored.
- **"Could not load face model" / ONNX errors:** the models are missing or incomplete — repeat the download step.
- **Radar always shows the same small distance:** check nothing is directly in front of the sensor, and check its cable.

## Credits

- Face models from the [OpenCV Model Zoo](https://github.com/opencv/opencv_zoo); see that repository for their licences.
- Robot hardware and original pin mapping by [Adeept](https://www.adeept.com/) ([Adeept_AWR](https://github.com/adeept/Adeept_AWR)).
