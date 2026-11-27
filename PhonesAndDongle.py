import csv
from datetime import datetime
import time
from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import BlockingOSCUDPServer

IP = "127.0.0.1"
PORT = 39539  # SlimeVR VMC Port Out
CSV_FILE = "all_sensors_data.csv"

# Map VMC target names to friendly labels
TARGET_SENSORS = {
    "human://CHEST": "Chest",
    "human://RIGHT_KNEE": "RightThigh",
    "human://RIGHT_FOOT": "RightLeg",
}

# Sampling speed control per sensor (10 samples per second)
SAMPLES_PER_SECOND = 30
LOG_INTERVAL = 1.0 / SAMPLES_PER_SECOND
last_log_times = {target: 0.0 for target in TARGET_SENSORS}

# Track unique (address, first_arg) pairs seen so far
seen_streams = set()


def init_csv():
    """Initializes the CSV log file with proper column headers."""
    with open(CSV_FILE, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Timestamp",
            "Address",
            "TargetName",
            "SensorLabel",
            "PosX",
            "PosY",
            "PosZ",
            "RotX",
            "RotY",
            "RotZ",
               "RotW",
        ])


init_csv()


def log_seen_stream(address, *args):
    first_arg = args[0] if args else None
    key = (address, str(first_arg))
    if key not in seen_streams:
        seen_streams.add(key)
        print(f"[NEW STREAM] addr={address} | arg0={first_arg} | argc={len(args)}")


def handle_tracker_packet(address, *args):
    log_seen_stream(address, *args)

    if len(args) < 8:
        return

    name = str(args[0])
    if name not in TARGET_SENSORS:
        return

    current_time = time.time()
    if current_time - last_log_times[name] >= LOG_INTERVAL:
        last_log_times[name] = current_time
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        sensor_label = TARGET_SENSORS[name]

        pos_x, pos_y, pos_z = args[1], args[2], args[3]
        rot_x, rot_y, rot_z, rot_w = args[4], args[5], args[6], args[7]

        with open(CSV_FILE, mode="a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                timestamp,
                address,
                name,
                sensor_label,
                pos_x,
                pos_y,
                pos_z,
                rot_x,
                rot_y,
                rot_z,
                rot_w,
            ])

        print(
            f"[{timestamp}] {sensor_label} ({name}) -> "
            f"Pos: ({pos_x:.3f}, {pos_y:.3f}, {pos_z:.3f}) | "
            f"Rot: ({rot_x:.3f}, {rot_y:.3f}, {rot_z:.3f}, {rot_w:.3f})"
        )


dispatcher = Dispatcher()
dispatcher.map("/VMC/Ext/Tra/Pos", handle_tracker_packet)
dispatcher.map("/*", log_seen_stream)

server = None
try:
    server = BlockingOSCUDPServer((IP, PORT), dispatcher)
    server.timeout = 0.5
    print(
        f"Listening on {IP}:{PORT} for {list(TARGET_SENSORS.values())}. "
        f"Logging to '{CSV_FILE}'... Press Ctrl+C to stop."
    )

    while True:
        server.handle_request()

except KeyboardInterrupt:
    print("\nStopping logger...")
finally:
    if server:
        server.server_close()
        print("Socket closed successfully. Port is free.")