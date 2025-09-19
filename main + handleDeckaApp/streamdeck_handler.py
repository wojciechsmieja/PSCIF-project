import json
import time
import serial
import serial.tools.list_ports
import pyautogui
import subprocess
import ctypes
from ctypes import POINTER, cast
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

# ====== Funkcje do audio ======
def get_device_volume(device_type="playback"):
    #device_type to "playback" (głośniki) albo "capture" (mikrofon)
    if device_type == "playback":
        devices = AudioUtilities.GetSpeakers()
    elif device_type == "capture":
        devices = AudioUtilities.GetMicrophone()
    else:
        raise ValueError("device_type must be 'playback' or 'capture'")

    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))

volume_out = get_device_volume("playback")  
volume_mic = get_device_volume("capture")

# Głośniki - sterowanie
def volume_up():
    volume_out.VolumeStepUp(None)
    print("[AUDIO] Volume UP")

def volume_down():
    volume_out.VolumeStepDown(None)
    print("[AUDIO] Volume DOWN")

def volume_toggle_mute():
    current = volume_out.GetMute()
    volume_out.SetMute(0 if current else 1, None)
    print(f"[AUDIO] Speakers mute -> {not current}")

# Mikrofon
def mic_volume_up():
    volume_mic.VolumeStepUp(None)
    print("[AUDIO] Mic Volume UP")

def mic_volume_down():
    volume_mic.VolumeStepDown(None)
    print("[AUDIO] Mic Volume DOWN")

def mic_toggle_mute():
    current = volume_mic.GetMute()
    volume_mic.SetMute(0 if current else 1, None)
    print(f"[AUDIO] Mic mute -> {not current}")


# Przypisane akcje
def action_open_app():
    print("[ACTION] Otwórz aplikację (configurator) - TODO")

def action_toggle_music():
    VK_MEDIA_PLAY_PAUSE = 0xB3
    ctypes.windll.user32.keybd_event(VK_MEDIA_PLAY_PAUSE, 0, 0, 0)
    ctypes.windll.user32.keybd_event(VK_MEDIA_PLAY_PAUSE, 0, 2, 0)
    print("[ACTION] Start/Stop muzyka")

def action_open_browser():
    subprocess.Popen(["start", "chrome"], shell=True)
    print("[ACTION] Open browser")

def action_mute_mic():
    mic_toggle_mute()

def action_screenshot():
    pyautogui.screenshot("screenshot.png")
    print("[ACTION] Screenshot saved")

def action_recording():
    print("[ACTION] Nagrywanie - mozna dodac...")

def action_open_discord():
    subprocess.Popen(["start", "discord"], shell=True)
    print("[ACTION] Open Discord")

def action_open_spotify():
    subprocess.Popen(["start", "spotify"], shell=True)
    print("[ACTION] Open Spotify")

def action_open_settings():
    subprocess.Popen(["start", "ms-settings:"], shell=True)
    print("[ACTION] Open Windows Settings")


# mapa
ACTION_MAP = {
    "open_app": action_open_app,
    "toggle_music": action_toggle_music,
    "take_screenshot": action_screenshot,
    "toggle_recording": action_recording,
    "mute_mic": action_mute_mic,
    "open_browser": action_open_browser,
    "open_discord": action_open_discord,
    "open_spotify": action_open_spotify,
    "open_settings": action_open_settings,
}


# handshake
def find_pico_port():
    ports = serial.tools.list_ports.comports()
    for port in ports:
        try:
            ser = serial.Serial(port.device, 115200, timeout=1)
            time.sleep(1)
            ser.write(b"IDENTIFY_STREAMDECK\n")
            resp = ser.readline().decode().strip()
            ser.close()
            if resp == "STREAMDECK_PICO_W_OK":
                return port.device
        except Exception:
            continue
    return None

def handle_event(event):
    etype = event.get("type")
    if etype == "button":
        action = event.get("action")
        func = ACTION_MAP.get(action)
        if func:
            func()
        else:
            print(f"[BUTTON] Brak przypisanej funkcji: {action}")

    elif etype == "encoder":
        eid = event.get("id")
        kind = event.get("event")
        value = event.get("value")

        if eid == 1:  # Mikrofon
            if kind == "turn":
                if value == "right":
                    mic_volume_up()
                else:
                    mic_volume_down()
            elif kind == "press":
                mic_toggle_mute()

        elif eid == 2:  
            if kind == "turn":
                if value == "right":
                    volume_up()
                else:
                    volume_down()
            elif kind == "press":
                volume_toggle_mute()

def main():
    while True:
        port = find_pico_port()
        if not port:
            print("Czekam na Pico...")
            time.sleep(2)
            continue

        try:
            print(f"Łączenie z {port}...")
            ser = serial.Serial(port, 115200, timeout=1)
            time.sleep(2)

            # Handshake
            ser.write(b"IDENTIFY_STREAMDECK\n")
            resp = ser.readline().decode().strip()
            if resp != "STREAMDECK_PICO_W_OK":
                print("Handshake nieudany:", resp)
                ser.close()
                time.sleep(2)
                continue

            print("Połączono z Pico StreamDeck")

            while True:
                line = ser.readline().decode(errors="ignore").strip()
                if not line:
                    continue
                if line.startswith("[JSON->PC]"):
                    data = line.replace("[JSON->PC] ", "")
                    event = json.loads(data)
                    handle_event(event)
        except Exception as e:
            print(f"[ERROR] {e}, rozłączono.")
            try:
                ser.close()
            except:
                pass
            time.sleep(2)

if __name__ == "__main__":
    main()
