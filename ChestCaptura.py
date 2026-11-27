import csv
from datetime import datetime
import time
from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import BlockingOSCUDPServer

IP = "127.0.0.1"
PORT = 39539  # SlimeVR VMC Port Out
CSV_FILE = "chest_sensor_data.csv"

# Sampling speed control (10 samples per second)
SAMPLES_PER_SECOND = 10
LOG_INTERVAL = 1.0 / SAMPLES_PER_SECOND
last_log_time = 0.0


def init_csv():
    """Initializes the CSV log file with proper column headers."""
    with open(CSV_FILE, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Timestamp",
            "Address",
            "TargetName",
            "PosX",
            "PosY",
            "PosZ",
            "RotX",
            "RotY",
            "RotZ",
            "RotW",
        ])


# Initialize the CSV file on startup
init_csv()


def handle_chest_tracker_packet(address, *args):
    global last_log_time

    # We specifically target the live tracker translator stream (/VMC/Ext/Tra/Pos)
    if len(args) >= 8 and str(args[0]) == "human://CHEST":
        current_time = time.time()
        if current_time - last_log_time >= LOG_INTERVAL:
            last_log_time = current_time
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

            name = args[0]
            pos_x, pos_y, pos_z = args[1], args[2], args[3]
            rot_x, rot_y, rot_z, rot_w = args[4], args[5], args[6], args[7]

            with open(CSV_FILE, mode="a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    timestamp,
                    address,
                    name,
                    pos_x,
                    pos_y,
                    pos_z,
                    rot_x,
                    rot_y,
                    rot_z,
                    rot_w,
                ])

            print(
                f"[{timestamp}] Saved Live {name} -> Pos: ({pos_x:.3f},"
                f" {pos_y:.3f}, {pos_z:.3f}) | Rot: ({rot_x:.3f}, {rot_y:.3f},"
                f" {rot_z:.3f}, {rot_w:.3f})"
            )


# Setup OSC dispatcher mapping - ONLY listen to translator position stream for the chest tracker
dispatcher = Dispatcher()
dispatcher.map("/VMC/Ext/Tra/Pos", handle_chest_tracker_packet)

server = None
try:
    server = BlockingOSCUDPServer((IP, PORT), dispatcher)
    server.timeout = 0.5
    print(
        f"Listening on {IP}:{PORT} for live Chest tracker data. Logging to"
        f" '{CSV_FILE}'... Press Ctrl+C to stop."
    )

    while True:
        server.handle_request()

except KeyboardInterrupt:
    print("\nStopping logger...")
finally:
    if server:
        server.server_close()
        print("Socket closed successfully. Port is free.")