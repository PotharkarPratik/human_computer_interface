import cv2
import mediapipe as mp
import pyautogui
import numpy as np
import time
import keyboard
import threading
import json
import queue
import sounddevice as sd
from vosk import Model, KaldiRecognizer

# ---------------- Voice Recognition Setup ----------------
voice_click = False
scrolling = False  # Toggle scrolling mode

def listen_for_commands():
    global voice_click, scrolling
    q = queue.Queue()
    model = Model(r"vosk-model-small-en-us-0.15")
    rec = KaldiRecognizer(model, 16000)

    def audio_callback(indata, frames, time_info, status):
        if status:
            print("Audio status:", status)
        q.put(bytes(indata))

    with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype='int16',
                           channels=1, callback=audio_callback):
        print("Listening for voice commands...")
        while True:
            data = q.get()
            if rec.AcceptWaveform(data):
                result = json.loads(rec.Result())
                text = result.get("text", "").lower()
                print("Recognized:", text)
                if "click" in text or "press" in text or "like" in text:
                    voice_click = True
                elif "scroll" in text or "ok" in text:
                    scrolling = not scrolling
                    print(f"Scrolling mode {'enabled' if scrolling else 'disabled'}")

# Start voice recognition in a separate thread
listener_thread = threading.Thread(target=listen_for_commands, daemon=True)
listener_thread.start()

# ---------------- Main Setup ----------------
cap = cv2.VideoCapture(0)
face_mesh = mp.solutions.face_mesh.FaceMesh(refine_landmarks=True)
screen_w, screen_h = pyautogui.size()

sensitivity = 2
dead_zone = 0.03
smoothing = 0.2
cursor_x, cursor_y = screen_w // 2, screen_h // 2

blink_start = None
EAR_THRESHOLD = 0.20
BLINK_HOLD_DURATION = 0.5

calibrated_nose_x = 0.5
calibrated_nose_y = 0.5
calibration_frames = 30
calibration_data = []

keyboard_opened = False
last_keyboard_time = 0
keyboard_cooldown = 5  # seconds

SCROLL_SENSITIVITY = 50

def eye_aspect_ratio(p1, p2, p3, p4, p5, p6):
    A = np.linalg.norm(np.array([p2.x, p2.y]) - np.array([p6.x, p6.y]))
    B = np.linalg.norm(np.array([p3.x, p3.y]) - np.array([p5.x, p5.y]))
    C = np.linalg.norm(np.array([p1.x, p1.y]) - np.array([p4.x, p4.y]))
    return (A + B) / (2.0 * C)

cv2.namedWindow("Nose Tracking Cursor", cv2.WINDOW_NORMAL)
cv2.resizeWindow("Nose Tracking Cursor", 800, 600)

# Main Loop 
while True:
    ret, frame = cap.read()
    if not ret:
        continue

    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = face_mesh.process(rgb_frame)

    if results.multi_face_landmarks:
        landmarks = results.multi_face_landmarks[0].landmark

        # Draw eye landmarks
        eye_indices = [33, 133, 160, 158, 153, 144, 362, 263, 385, 387, 373, 380]
        for idx in eye_indices:
            px, py = int(landmarks[idx].x * w), int(landmarks[idx].y * h)
            cv2.circle(frame, (px, py), 3, (0, 0, 255), -1)

        # Nose tracking
        nose = landmarks[1]
        nose_x, nose_y = nose.x, nose.y

        # Calibration
        if calibration_frames > 0:
            calibration_data.append((nose_x, nose_y))
            calibration_frames -= 1
            cv2.putText(frame, "Calibrating... Please look straight", (30, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
            cv2.imshow("Nose Tracking Cursor", frame)
            if cv2.waitKey(1) & 0xFF == 27:
                break
            continue
        elif calibration_frames == 0:
            avg_x = sum(p[0] for p in calibration_data) / len(calibration_data)
            avg_y = sum(p[1] for p in calibration_data) / len(calibration_data)
            calibrated_nose_x, calibrated_nose_y = avg_x, avg_y
            calibration_frames = -1

        dx = nose_x - calibrated_nose_x
        dy = nose_y - calibrated_nose_y

        # Horizontal movement always controls X
        move_x = 0 if abs(dx) < dead_zone else np.sign(dx) * (abs(dx) - dead_zone)
        target_x = cursor_x + int(move_x * sensitivity * screen_w)
        cursor_x = int((1 - smoothing) * cursor_x + smoothing * target_x)
        cursor_x = np.clip(cursor_x, 0, screen_w - 1)

        # Vertical movement
        if scrolling:
            # Scroll instead of moving Y
            if abs(dy) > dead_zone:
                scroll_amount = int(-dy * SCROLL_SENSITIVITY * 15)
                pyautogui.scroll(scroll_amount)
        else:
            move_y = 0 if abs(dy) < dead_zone else np.sign(dy) * (abs(dy) - dead_zone)
            target_y = cursor_y + int(move_y * sensitivity * screen_h)
            cursor_y = int((1 - smoothing) * cursor_y + smoothing * target_y)
            cursor_y = np.clip(cursor_y, 0, screen_h - 1)

        # Move cursor
        pyautogui.moveTo(cursor_x, cursor_y)

        # Mouth click / keyboard
        upper_lip = landmarks[13]
        lower_lip = landmarks[14]
        mouth_distance = abs(upper_lip.y - lower_lip.y)
        current_time = time.time()

        if 0.03 < mouth_distance < 0.06:
            pyautogui.click()
        elif mouth_distance > 0.06 and not keyboard_opened and (current_time - last_keyboard_time > keyboard_cooldown):
            keyboard.press('windows')
            keyboard.press_and_release('h')
            keyboard.release('windows')
            keyboard_opened = True
            last_keyboard_time = current_time
        if mouth_distance < 0.03:
            keyboard_opened = False

        # Blink for right click
        left_ear = eye_aspect_ratio(landmarks[33], landmarks[160], landmarks[158], landmarks[133], landmarks[153], landmarks[144])
        right_ear = eye_aspect_ratio(landmarks[362], landmarks[385], landmarks[387], landmarks[263], landmarks[373], landmarks[380])
        avg_ear = (left_ear + right_ear) / 2

        if avg_ear < EAR_THRESHOLD:
            if blink_start is None:
                blink_start = time.time()
            elif time.time() - blink_start > BLINK_HOLD_DURATION:
                pyautogui.rightClick()
                blink_start = None
        else:
            blink_start = None

        # Voice click double click
        if voice_click:
            pyautogui.click(clicks=1, interval=0.1)
            print("Performed double left click by voice")
            cv2.putText(frame, "Voice Double Click Triggered", (30, 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            voice_click = False

        # Nose visual
        cx, cy = int(nose_x * w), int(nose_y * h)
        cv2.circle(frame, (cx, cy), 6, (0, 255, 255), -1)

        # Dead zone rectangle
        dz_left = int((calibrated_nose_x - dead_zone) * w)
        dz_right = int((calibrated_nose_x + dead_zone) * w)
        dz_top = int((calibrated_nose_y - dead_zone) * h)
        dz_bottom = int((calibrated_nose_y + dead_zone) * h)
        cv2.rectangle(frame, (dz_left, dz_top), (dz_right, dz_bottom), (255, 255, 255), 1)

        # Scrolling indicator
        if scrolling:
            cv2.putText(frame, "Scrolling Mode ON", (30, 90),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

    cv2.imshow("Nose Tracking Cursor", frame)

    if cursor_x < 10 and cursor_y < 10:
        break

    if cv2.waitKey(1) & 0xFF == 27:
        break

cap.release()
cv2.destroyAllWindows()
