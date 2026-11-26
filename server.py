import asyncio
import json
import os
import socket
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import websockets
import vgamepad as vg

# DualShock 4 emulation uses built-in Windows HID drivers (bypasses missing xusb22.sys)
gamepad = vg.VDS4Gamepad()

BUTTON_MAP = {
    "CROSS": vg.DS4_BUTTONS.DS4_BUTTON_CROSS,           # Short Pass / Tackle
    "CIRCLE": vg.DS4_BUTTONS.DS4_BUTTON_CIRCLE,         # Shoot / Clear
    "SQUARE": vg.DS4_BUTTONS.DS4_BUTTON_SQUARE,         # Lob Pass / Slide Tackle
    "TRIANGLE": vg.DS4_BUTTONS.DS4_BUTTON_TRIANGLE,     # Through Ball / GK Rush
    "L1": vg.DS4_BUTTONS.DS4_BUTTON_SHOULDER_LEFT,      # Player Switch / Modifier
    "R1": vg.DS4_BUTTONS.DS4_BUTTON_SHOULDER_RIGHT,     # Finesse / Second Defender
    "L2": vg.DS4_BUTTONS.DS4_BUTTON_TRIGGER_LEFT,       # Jockey / Shield
    "R2": vg.DS4_BUTTONS.DS4_BUTTON_TRIGGER_RIGHT,      # Sprint
    "OPTIONS": vg.DS4_BUTTONS.DS4_BUTTON_OPTIONS,       # Pause
    "SHARE": vg.DS4_BUTTONS.DS4_BUTTON_SHARE,           # Tactics / Select
}

DPAD_MAP = {
    "NONE": vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_NONE,
    "UP": vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_NORTH,
    "DOWN": vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_SOUTH,
    "LEFT": vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_WEST,
    "RIGHT": vg.DS4_DPAD_DIRECTIONS.DS4_BUTTON_DPAD_EAST,
}

def get_local_ips():
    ips = []
    for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
        ip = info[4][0]
        if not ip.startswith("127.") and ip not in ips:
            ips.append(ip)
    return ips

async def handle_ws(websocket):
    print("Phone connected!")
    try:
        async for msg in websocket:
            data = json.loads(msg)
            msg_type = data.get("type")

            if msg_type == "btn":
                name = data["name"]
                down = data["down"]
                btn = BUTTON_MAP.get(name)
                if btn:
                    if down:
                        gamepad.press_button(button=btn)
                    else:
                        gamepad.release_button(button=btn)

                # Also drive analog triggers for L2/R2 so FIFA Sprint & Jockey always register
                if name == "L2":
                    gamepad.left_trigger_float(value_float=1.0 if down else 0.0)
                elif name == "R2":
                    gamepad.right_trigger_float(value_float=1.0 if down else 0.0)

            elif msg_type == "dpad":
                direction = DPAD_MAP.get(data["dir"], DPAD_MAP["NONE"])
                gamepad.directional_pad(direction=direction)

            elif msg_type == "stick":
                # DS4 Y-axis is inverted relative to screen coordinates in vgamepad
                x = max(-1.0, min(1.0, float(data["x"])))
                y = max(-1.0, min(1.0, float(data["y"])))
                gamepad.left_joystick_float(x_value_float=x, y_value_float=y)

            elif msg_type == "rstick":
                x = max(-1.0, min(1.0, float(data["x"])))
                y = max(-1.0, min(1.0, float(data["y"])))
                gamepad.right_joystick_float(x_value_float=x, y_value_float=y)

            gamepad.update()
    except websockets.exceptions.ConnectionClosed:
        print("Phone disconnected. Resetting controller...")
        gamepad.reset()
        gamepad.update()

def start_http():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    ThreadingHTTPServer(("0.0.0.0", 8000), SimpleHTTPRequestHandler).serve_forever()

async def main():
    threading.Thread(target=start_http, daemon=True).start()
    print("\n=== FIFA 22 Phone Controller Ready ===")
    for ip in get_local_ips():
        print(f"Open on your phone browser:  http://{ip}:8000")
    print("=====================================\n")
    async with websockets.serve(handle_ws, "0.0.0.0", 8765):
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())