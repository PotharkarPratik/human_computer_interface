import os
import json
import queue
import time
import threading
import datetime
import webbrowser
import subprocess

import numpy as np
import sounddevice as sd
import pyttsx3
import pyautogui
import wikipedia
from AppOpener import open as app_open 
from AppOpener import close as app_close
import screen_brightness_control as sbc
from vosk import Model, KaldiRecognizer

# --- FIX 1: ENSURE WINDOWS COMMANDS WORK ---
# This fixes the "'explorer' is not recognized" error
if os.name == 'nt':
    os.environ["PATH"] += os.pathsep + r"C:\Windows"

speaking_now = False

# ================= CONFIGURATION =================
VOSK_MODEL_PATH = r"vosk-model-small-en-us-0.15" 

if not os.path.exists(VOSK_MODEL_PATH):
    print(f"CRITICAL ERROR: Please download the Vosk model and place it at: {VOSK_MODEL_PATH}")
    exit(1)

# ================= DUMMY UI (Fallback) =================
class ConsoleUI:
    def set_status(self, status):
        print(f"\n[UI STATUS]: {status.upper()}")
    
    def set_energy(self, energy):
        pass 
        
    def start(self):
        print("System Online.")

try:
    from ui import VoiceUI
    ui = VoiceUI()
except ImportError:
    ui = ConsoleUI()

# ================= TEXT TO SPEECH =================
# We declare 'engine' as None globally. It will be initialized inside the thread.
engine = None 

def speak(text):
    global speaking_now, engine
    
    # Safety check: If engine isn't ready, we can't speak
    if engine is None:
        print(f"[Silent Log] Jarvis: {text}")
        return

    speaking_now = True
    print(f"Jarvis: {text}")
    ui.set_status("speaking")

    try:
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        print(f"Speech Error: {e}")

    ui.set_status("idle")
    speaking_now = False


# ================= CORE FUNCTIONS =================
def wish():
    hour = datetime.datetime.now().hour
    if hour < 12:
        greeting = "Good morning"
    elif hour < 18:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"
    speak(f"{greeting}. I am online.")

def take_screenshot():
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = f"screenshot_{timestamp}.png"
    pyautogui.screenshot(filename)
    speak(f"Screenshot saved as {filename}")

# ================= MAIN LOOP =================
q = queue.Queue()

def audio_callback(indata, frames, time_info, status):
    if speaking_now:
        return  # Do NOT capture mic while Jarvis speaks

    if status:
        print(status, flush=True)

    volume = np.linalg.norm(indata) / len(indata)
    ui.set_energy(min(volume * 10, 1.0))

    q.put(bytes(indata))


def jarvis_loop():
    global engine

    # --- FIX 2: THREAD-LOCAL AUDIO INIT ---
    # We initialize the engine HERE, inside the thread that uses it.
    try:
        engine = pyttsx3.init(driverName='sapi5')
        engine.setProperty("rate", 170)
        engine.setProperty("volume", 1.0)
        
        voices = engine.getProperty('voices')
        try:
            engine.setProperty('voice', voices[1].id)
        except IndexError:
            engine.setProperty('voice', voices[0].id)
    except Exception as e:
        print(f"CRITICAL: Failed to initialize TTS engine: {e}")
        return

    # Now we can speak
    wish()
    
    # Load Model
    if not os.path.exists(VOSK_MODEL_PATH):
        speak("Voice model not found.")
        return

    model = Model(VOSK_MODEL_PATH)
    rec = KaldiRecognizer(model, 16000)

    with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype="int16",
                           channels=1, callback=audio_callback):
        
        ui.set_status("listening")
        
        while True:
            data = q.get()
            if rec.AcceptWaveform(data):
                result = json.loads(rec.Result())
                text = result.get("text", "").lower().strip()
                
                # --- FIX 3: TEXT CORRECTION LAYER ---
                # Fixes common misheard words
                text = text.replace("what's up", "whatsapp")
                text = text.replace("what sup", "whatsapp")
                text = text.replace("power point", "powerpoint")
                
                if not text:
                    continue

                print(f"User: {text}")

                # ================= LOGIC HANDLER =================
                
                # --- APP CONTROL ---
                if "open" in text and ("website" not in text):
                    app_name = text.replace("open", "").strip()
                    speak(f"Opening {app_name}")
                    try:
                        app_open(app_name, match_closest=True, throw_error=True)
                    except:
                        speak(f"I couldn't find {app_name}")

                elif "close" in text and "window" not in text:
                    app_name = text.replace("close", "").strip()
                    speak(f"Closing {app_name}")
                    app_close(app_name, match_closest=True, output=False)

                # --- BROWSER / WEB ---
                elif "what" in text or "why" in text or "when" in text or "who" in text or "google" in text:
                    query = text.replace("search for", "").replace("google", "").strip()
                    speak(f"Searching Google for {query}")
                    webbrowser.open(f"https://www.google.com/search?q={query}")

                elif "play" in text:
                    query = text.replace("youtube", "").replace("play", "").strip()
                    speak(f"Playing {query} on YouTube")
                    webbrowser.open(f"https://www.youtube.com/results?search_query={query}")

                elif "search" in text:
                    query = text.replace("wikipedia", "").replace("who is", "").replace("what is", "").strip()
                    speak("Searching Wikipedia...")
                    try:
                        results = wikipedia.summary(query, sentences=2)
                        speak(results)
                    except:
                        speak("I couldn't find that on Wikipedia.")

                # --- SYSTEM CONTROL ---
                elif "volume up" in text:
                    pyautogui.press("volumeup")
                    speak("Volume increased")
                
                elif "volume down" in text:
                    pyautogui.press("volumedown")
                    speak("Volume decreased")
                
                elif "mute" in text:
                    pyautogui.press("volumemute")
                    speak("Muted")

                elif "brightness up" in text:
                    current = sbc.get_brightness()
                    new_level = min(current[0] + 10, 100)
                    sbc.set_brightness(new_level)
                    speak("Brightness increased")

                elif "brightness down" in text:
                    current = sbc.get_brightness()
                    new_level = max(current[0] - 10, 0)
                    sbc.set_brightness(new_level)
                    speak("Brightness decreased")

                elif "screenshot" in text:
                    take_screenshot()

                # --- WINDOW MANAGEMENT ---
                elif "minimize" in text:
                    pyautogui.hotkey('win', 'down')
                    pyautogui.hotkey('win', 'down') 
                
                elif "maximize" in text:
                    pyautogui.hotkey('win', 'up')
                
                elif "switch window" in text or "alt tab" in text:
                    pyautogui.hotkey('alt', 'tab')
                
                elif "show desktop" in text:
                    pyautogui.hotkey('win', 'd')

                elif "close window" in text or "close this" in text or "out" in text:
                    pyautogui.hotkey('alt', 'f4')
                    speak("Window closed")

                # --- MEDIA CONTROL ---
                elif "pause" in text or "stop music" in text:
                    pyautogui.press("playpause")
                elif "play music" in text:
                    pyautogui.press("playpause")
                elif "next song" in text:
                    pyautogui.press("nexttrack")

                # --- UTILITIES ---
                elif "time" in text:
                    strTime = datetime.datetime.now().strftime("%I:%M %p")
                    speak(f"The time is {strTime}")
                
                elif "date" in text:
                    strDate = datetime.datetime.now().strftime("%B %d, %Y")
                    speak(f"Today is {strDate}")

                elif "type" in text:
                    msg = text.replace("type", "").strip()
                    pyautogui.write(msg)

                # --- POWER ---
                elif "shutdown" in text:
                    speak("Shutting down the system.")
                    time.sleep(3)
                    os.system("shutdown /s /t 1")
                
                elif "restart" in text:
                    speak("Restarting the system.")
                    os.system("shutdown /r /t 1")

                elif "exit" in text or "quit" in text:
                    speak("Going offline.")
                    os._exit(0)

                ui.set_status("listening")

# ================= STARTUP =================
if __name__ == "__main__":
    t = threading.Thread(target=jarvis_loop, daemon=True)
    t.start()
    
    ui.start()