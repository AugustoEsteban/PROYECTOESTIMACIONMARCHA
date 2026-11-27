import csv
import time
from datetime import datetime
from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import BlockingOSCUDPServer

# Configuration
IP = "127.0.0.1"
PORT = 39539  # SlimeVR VMC Port Out
CSV_FILE = "sensor_data.csv"

# Target bones to capture (adjust or add names as needed)
# Target bones for Left Thigh/Leg in VMC format
TARGET_BONES = {"Chest"}

# Sampling speed control
SAMPLES_PER_SECOND = 30
LOG_INTERVAL = 1.0 / SAMPLES_PER_SECOND
last_log_time = 0.0

# Initialize CSV file with clean headers
headers = ["Timestamp", "Joint", "PosX", "PosY", "PosZ", "RotX", "RotY", "RotZ", "RotW"]
with open(CSV_FILE, mode="w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(headers)

print(f"Listening on {IP}:{PORT} for bones: {list(TARGET_BONES)}...")


# Track last log time individually for each bone
last_log_time = {}


def right_arm_handler(address, *args):
    current_time = time.time()

    if address != "/VMC/Ext/Bone/Pos":
        return

    joint_name = args[0] if len(args) > 0 else ""
    if joint_name not in TARGET_BONES:
        return

    # Check timer specifically for THIS joint name
    last_time = last_log_time.get(joint_name, 0.0)

    if current_time - last_time >= LOG_INTERVAL:
        last_log_time[joint_name] = current_time
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

        pos_x = args[1] if len(args) > 1 else 0.0
        pos_y = args[2] if len(args) > 2 else 0.0
        pos_z = args[3] if len(args) > 3 else 0.0
        rot_x = args[4] if len(args) > 4 else 0.0
        rot_y = args[5] if len(args) > 5 else 0.0
        rot_z = args[6] if len(args) > 6 else 0.0
        rot_w = args[7] if len(args) > 7 else 1.0

        row = [
            timestamp,
            joint_name,
            pos_x,
            pos_y,
            pos_z,
            rot_x,
            rot_y,
            rot_z,
            rot_w,
        ]
        print(
            f"[{timestamp}] {joint_name} -> Rot: ({rot_x:.3f}, {rot_y:.3f}, {rot_z:.3f}, {rot_w:.3f})"
        )

        #with open(CSV_FILE, mode="a", newline="") as f:
          #  writer = csv.writer(f)
          #  writer.writerow(row)

dispatcher = Dispatcher()
dispatcher.set_default_handler(right_arm_handler)

server = BlockingOSCUDPServer((IP, PORT), dispatcher)
server.timeout = 0.5  # Prevents socket blocking on interrupt

try:
    while True:
        server.handle_request()
except KeyboardInterrupt:
    print("\nData collection stopped.")
finally:
    server.server_close()
    print("Socket connection safely released.")