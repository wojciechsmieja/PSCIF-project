import sys
import json
import time
import machine
import neopixel
import uselect

# piny
PIN_CONFIG = {
    "NEOPIXEL_PIN": 0,
    "NUM_LEDS": 9,
    "BUTTON_PINS": [2,3,4,5,6,7,8,9,10],
    "ENC1_A": 11, "ENC1_B": 12, "ENC1_BTN": 13,
    "ENC2_A": 14, "ENC2_B": 15, "ENC2_BTN": 16
}

DEBOUNCE_MS = 50
ENC_POLL_INTERVAL = 0.005
CONFIG_FILE = "config.json"

# ledy
NUM_LEDS = PIN_CONFIG["NUM_LEDS"]
np = neopixel.NeoPixel(machine.Pin(PIN_CONFIG["NEOPIXEL_PIN"]), NUM_LEDS)

config = {} 

# buttons
buttons = []
for p in PIN_CONFIG["BUTTON_PINS"]:
    btn = machine.Pin(p, machine.Pin.IN, machine.Pin.PULL_UP)
    buttons.append({"pin": btn, "last_state": btn.value(), "last_time": time.ticks_ms()})

# enkodery
encoders = {
    1: {"a": machine.Pin(PIN_CONFIG["ENC1_A"], machine.Pin.IN, machine.Pin.PULL_UP),
        "b": machine.Pin(PIN_CONFIG["ENC1_B"], machine.Pin.IN, machine.Pin.PULL_UP),
        "btn": machine.Pin(PIN_CONFIG["ENC1_BTN"], machine.Pin.IN, machine.Pin.PULL_UP),
        "last_a": None, "last_b": None, "last_btn": None, "last_btn_time": 0},
    2: {"a": machine.Pin(PIN_CONFIG["ENC2_A"], machine.Pin.IN, machine.Pin.PULL_UP),
        "b": machine.Pin(PIN_CONFIG["ENC2_B"], machine.Pin.IN, machine.Pin.PULL_UP),
        "btn": machine.Pin(PIN_CONFIG["ENC2_BTN"], machine.Pin.IN, machine.Pin.PULL_UP),
        "last_a": None, "last_b": None, "last_btn": None, "last_btn_time": 0}
}

for e in encoders.values():
    e["last_a"] = e["a"].value()
    e["last_b"] = e["b"].value()
    e["last_btn"] = e["btn"].value()

# convert hex to RGB
def hex_to_rgb(hex_color):
    try:
        hex_color = hex_color.lstrip('#')
        if len(hex_color) != 6:
            return (0, 0, 0)
        return (int(hex_color[0:2], 16),
                int(hex_color[2:4], 16),
                int(hex_color[4:6], 16))
    except:
        return (0, 0, 0)

def set_led(index, hex_color):
    if 0 <= index < NUM_LEDS:
        np[index] = hex_to_rgb(hex_color)
        np.write()

def send_reply(obj):
    s = json.dumps(obj)
    print(f"[JSON->PC] {s}")
    sys.stdout.flush()

def apply_full_config(cfg):
    global config
    if "payload" not in cfg:
        send_reply({"type": "error", "error": "no_payload"})
        return

    cfg_map = {}
    for item in cfg["payload"]:
        key = item.get("key")
        action = item.get("action", "")
        color = item.get("color", "#000000")

        if isinstance(key, int) and 0 <= key < NUM_LEDS:
            cfg_map[key] = {"action": action, "color": color}
            set_led(key, color)
            print(f"[CONFIG] LED {key} -> {color}, action: {action}")
        else:
            print(f"[CONFIG WARNING] Invalid key: {key}")

    config = cfg_map
    send_reply({"type": "ack", "status": "ok"})
    save_config_to_file(cfg)

def load_config_from_file():
    global config
    try:
        with open(CONFIG_FILE, "r") as f:
            data = f.read().strip()
            if not data:
                raise ValueError("empty config file")
            cfg = json.loads(data)

        if cfg.get("type") == "full_config":
            apply_full_config(cfg)
            print("[CONFIG] Loaded from file")
        else:
            raise ValueError("invalid config format")

    except Exception as e:
        print(f"[CONFIG] No valid saved config, using defaults ({e})")
        cfg_map = {}
        for i in range(NUM_LEDS):
            cfg_map[i] = {"action": "", "color": "#330000"}
            set_led(i, "#330000")
        config = cfg_map

def save_config_to_file(cfg):
    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(cfg, f)
        print("[CONFIG] Saved to file")
    except Exception as e:
        print(f"[CONFIG ERROR] Could not save: {e}")

# send event
def send_key_event(key_index):
    if key_index not in config:
        print(f"[BUTTON WARNING] No config for button {key_index}")
        return

    action = config[key_index]["action"]
    print(f"[BUTTON] {key_index} pressed -> action: {action}")

    send_reply({
        "type": "button",
        "id": key_index,
        "action": action,
        "timestamp": time.ticks_ms()
    })

def send_encoder_event(encoder_id, kind, value=None):
    print(f"[ENCODER] Encoder {encoder_id} {kind} {value}")

    send_reply({
        "type": "encoder",
        "id": encoder_id,
        "event": kind,   # "turn" albo "press"
        "value": value,  # "left" / "right" albo None
        "timestamp": time.ticks_ms()
    })

#main loop
print("[STARTUP] Pico StreamDeck started")
sys.stdout.flush()

# LED start
for i in range(NUM_LEDS):
    set_led(i, "#330000")
time.sleep(0.1)

for _ in range(3):
    for i in range(NUM_LEDS):
        set_led(i, "#003300")
    time.sleep(0.2)
    for i in range(NUM_LEDS):
        set_led(i, "#000000")
    time.sleep(0.2)

load_config_from_file()

#
poller = uselect.poll()
poller.register(sys.stdin, uselect.POLLIN)

print("[READY] StreamDeck ready for use")

while True:
    now = time.ticks_ms()

    #wait for respond from pc
    if poller.poll(0):
        try:
            line = sys.stdin.readline()
            if line:
                line = line.strip()
                if not line:
                    continue

                if line == "IDENTIFY_STREAMDECK":
                    print("STREAMDECK_PICO_W_OK")
                    sys.stdout.flush()
                    continue

                try:
                    msg = json.loads(line)
                    print(f"[JSON<-PC] {msg}")

                    msg_type = msg.get("type")
                    if msg_type == "full_config":
                        apply_full_config(msg)
                    elif msg_type == "ping":
                        send_reply({"type": "pong", "timestamp": time.ticks_ms()})
                    else:
                        send_reply({
                            "type": "error",
                            "error": "unknown_type",
                            "got": msg_type
                        })
                except Exception as e:
                    send_reply({
                        "type": "error",
                        "error": "json_parse",
                        "msg": str(e),
                        "raw": line
                    })
        except Exception as e:
            print(f"[READER ERROR] {e}")


    #button pressed
    for idx, btn in enumerate(buttons):
        val = btn["pin"].value()
        if val != btn["last_state"]:
            if time.ticks_diff(now, btn["last_time"]) > DEBOUNCE_MS:
                if val == 0:
                    send_key_event(idx)
                btn["last_state"] = val
                btn["last_time"] = now

    # encoder press/
    for eid, e in encoders.items():
        a = e["a"].value()
        b = e["b"].value()

        if a != e["last_a"] and a == 0:
            direction = "right" if b == 1 else "left"
            send_encoder_event(eid, "turn", direction)

        e["last_a"] = a
        e["last_b"] = b

        btn_val = e["btn"].value()
        if btn_val != e["last_btn"]:
            if time.ticks_diff(now, e["last_btn_time"]) > DEBOUNCE_MS:
                if btn_val == 0:
                    send_encoder_event(eid, "press")
                e["last_btn"] = btn_val
                e["last_btn_time"] = now

    time.sleep(ENC_POLL_INTERVAL)