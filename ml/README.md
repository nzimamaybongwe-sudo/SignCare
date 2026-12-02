# SignCare ML Module (`ml/`)

- `gesture_classifier.py`: Hand landmark normalization (`normalize_landmarks` for 21 MediaPipe 3D landmarks) and baseline sign classifier (`classify_finger_state`).
- Browser Kiosk (`app/templates/kiosk/index.html`) also runs real-time MediaPipe Hands landmark detection in the browser without storing patient video.
