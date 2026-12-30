# AI Gesture Mouse

Control your computer mouse with hand gestures using a webcam, MediaPipe, and Python.

## Features

- Automatic webcam detection and live preview
- Hand landmark tracking with a visual overlay
- Cursor movement, pinch click, pinch-and-hold drag, and two-finger scrolling
- Adjustable camera, cursor, smoothing, gesture, and theme settings
- Gesture tracking continues when the app is minimized

## Run

Python 3.10 or newer is required.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m air_mouse.ui
```

Allow camera and mouse control when prompted. On Windows, make sure **Settings → Privacy & security → Camera → Let desktop apps access your camera** is enabled. Close other apps using the webcam if the preview is unavailable.

## Use gestures

Keep your hand visible in front of the camera. Move your index finger to move the cursor. Briefly pinch your thumb and index finger to click; hold the pinch to drag. Move two fingers to scroll. Minimize the window to keep tracking active; close the app to stop it.

Use the **Camera Preview** page to check the feed and select a camera. Tune behavior in **Settings** and **Gesture Manager**.

## Configuration

Settings are saved automatically in your user configuration folder. The project defaults are in [`settings.yaml`](settings.yaml). The MediaPipe hand model is included at [`models/hand_landmarker.task`](models/hand_landmarker.task).
