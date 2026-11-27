# -*- coding: utf-8 -*-
"""
Created on Wed Nov 25 18:09:18 2026

@author: Augus
"""

import pandas as pd
import numpy as np
from scipy.signal import savgol_filter
from scipy.spatial.transform import Rotation, Slerp

# ==========================================================
# 1. CONFIGURATION
# ==========================================================

INPUT_FILE = "all_sensors_data.csv"
OUTPUT_FILE = "participant_processed_fix1.csv"



##shank copiado a thigh



# Sampling frequency for the final synchronized dataset
SAMPLE_RATE = 30  # Hz

# CHANGE this according to where your RIGHT_KNEE tracker is placed:
# "Shank" or "Thigh"
KNEE_SEGMENT = "Shank"

SENSOR_MAP = {
    "human://CHEST": "Trunk",
    "human://RIGHT_KNEE": KNEE_SEGMENT,
    "human://RIGHT_FOOT": "Foot",
}

# Participant metadata (fill these in for this participant)
PARTICIPANT_INFO = {
    "Participant": "P001",
    "Sex": "",
    "Unable to walk on irregular surface": "",
    "Musculoskeletal or neurological disease": "",
    "Age": "",
    "Weight(kg)": "",
    "Height(cm)": "",
    "Leg Length(cm)": "",
    "class": "",
}

# ==========================================================
# 2. LOAD RAW DATA
# ==========================================================

df = pd.read_csv(INPUT_FILE)

required_columns = [
    "Timestamp",
    "TargetName",
    "PosX", "PosY", "PosZ",
    "RotX", "RotY", "RotZ", "RotW",
]

missing_columns = [c for c in required_columns if c not in df.columns]

if missing_columns:
    raise ValueError(f"Missing columns in raw CSV: {missing_columns}")

# Parse timestamps
df["Timestamp"] = pd.to_datetime(
    df["Timestamp"], errors="coerce"
)

global_start = df["Timestamp"].min()

df = df.dropna(subset=["Timestamp"])

# Convert position and rotation columns to numeric
numeric_columns = [
    "PosX", "PosY", "PosZ",
    "RotX", "RotY", "RotZ", "RotW",
]

for col in numeric_columns:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# Remove incomplete measurement packets
df = df.dropna(subset=numeric_columns)

# Map tracker IDs to our desired segment names
df["Segment"] = df["TargetName"].map(SENSOR_MAP)

df = df.dropna(subset=["Segment"])

# Sort by time
df = df.sort_values("Timestamp")

print("Sensors found in recording:")
print(df["Segment"].value_counts())

# ==========================================================
# 3. PREPARE EACH SENSOR
# ==========================================================

sensor_data = {}

for segment in ["Foot", "Shank", "Thigh", "Trunk"]:

    sensor_df = df[df["Segment"] == segment].copy()

    if sensor_df.empty:
        print(f"WARNING: No data found for {segment}")
        continue

    # Convert timestamps to seconds relative to this sensor's first sample
    sensor_df["Time"] = (
    sensor_df["Timestamp"] - global_start
                    ).dt.total_seconds()

    # Remove duplicate timestamps
    sensor_df = sensor_df.drop_duplicates(subset="Time")

    sensor_df = sensor_df.sort_values("Time")

    if len(sensor_df) < 5:
        print(f"WARNING: Too few samples for {segment}")
        continue

    times = sensor_df["Time"].to_numpy()

    positions = sensor_df[
        ["PosX", "PosY", "PosZ"]
    ].to_numpy()

    quaternions = sensor_df[
        ["RotX", "RotY", "RotZ", "RotW"]
    ].to_numpy()

    # Normalize quaternions
    q_norm = np.linalg.norm(quaternions, axis=1)

    valid = q_norm > 1e-8

    times = times[valid]
    positions = positions[valid]
    quaternions = quaternions[valid]

    quaternions = quaternions / q_norm[valid, None]

    if len(times) < 5:
        print(f"WARNING: Too few valid samples for {segment}")
        continue

    # SciPy expects quaternions in XYZW order
    rotations = Rotation.from_quat(quaternions)

    sensor_data[segment] = {
        "time": times,
        "position": positions,
        "rotation": rotations,
    }

# ==========================================================
# 4. CREATE A COMMON TIME GRID
# ==========================================================

if not sensor_data:
    raise ValueError("No usable sensor data found.")

# Use the overlapping time range shared by all available sensors
start_time = max(
    data["time"][0] for data in sensor_data.values()
)

end_time = min(
    data["time"][-1] for data in sensor_data.values()
)

if end_time <= start_time:
    raise ValueError(
        "Sensors have no overlapping recording time."
    )

dt = 1.0 / SAMPLE_RATE

common_time = np.arange(
    start_time, end_time, dt
)

if len(common_time) < 5:
    raise ValueError(
        "Recording overlap is too short for processing."
    )

print(f"Common samples: {len(common_time)}")
print(f"Processing at {SAMPLE_RATE} Hz")

# ==========================================================
# 5. INTERPOLATE POSITIONS AND ROTATIONS
# ==========================================================

processed = {}

for segment, data in sensor_data.items():

    times = data["time"]
    positions = data["position"]
    rotations = data["rotation"]

    # Interpolate positions onto common time grid
    interpolated_positions = np.column_stack([
        np.interp(
            common_time,
            times,
            positions[:, axis]
        )
        for axis in range(3)
    ])

    # Interpolate rotations using quaternion Slerp
    slerp = Slerp(times, rotations)

    interpolated_rotations = slerp(common_time)

    processed[segment] = {
        "position": interpolated_positions,
        "rotation": interpolated_rotations,
    }

# ==========================================================
# 6. CALCULATE ACCELERATION FROM POSITION
# ==========================================================

def calculate_acceleration(position, dt):

    # Smooth positions before differentiation.
    # Window length must be odd.
    window = min(
    9,
    len(position) if len(position) % 2 == 1
    else len(position) - 1
)

    if window < 5:
        # Fall back to numerical differentiation for short recordings
        velocity = np.gradient(position, dt, axis=0)
        acceleration = np.gradient(velocity, dt, axis=0)
        return acceleration

    # Smooth and calculate second derivative
    acceleration = savgol_filter(
        position,
        window_length=window,
        polyorder=3,
        deriv=2,
        delta=dt,
        axis=0
    )

    return acceleration

# ==========================================================
# 7. CALCULATE ANGULAR VELOCITY FROM QUATERNIONS
# ==========================================================

def calculate_angular_velocity(rotations, dt):

    angular_velocity = np.zeros(
        (len(rotations), 3)
    )

    for i in range(1, len(rotations)):

        # Relative rotation between two consecutive samples
        relative_rotation = (
            rotations[i - 1].inv() * rotations[i]
        )

        # Convert relative rotation to rotation vector
        rotvec = relative_rotation.as_rotvec()

        # Rotation vector divided by time = angular velocity
        angular_velocity[i] = rotvec / dt

    # First sample uses the second sample's estimate
    angular_velocity[0] = angular_velocity[1]

    # Convert rad/s to degrees/s
    angular_velocity = np.rad2deg(angular_velocity)

    # Smooth angular velocity
    window = min(
        9,
        len(angular_velocity)
        if len(angular_velocity) % 2 == 1
        else len(angular_velocity) - 1
    )

    if window >= 5:
        angular_velocity = savgol_filter(
            angular_velocity,
            window_length=window,
            polyorder=2,
            axis=0
        )

    return angular_velocity

# ==========================================================
# 8. BUILD THE FINAL WIDE DATASET
# ==========================================================

final_df = pd.DataFrame({
    "Timestamp_seconds": common_time - common_time[0]
})

for segment in ["Foot", "Shank", "Thigh", "Trunk"]:

    if segment not in processed:

        # Missing sensors receive blank columns
        for axis in ["X", "Y", "Z"]:
            final_df[f"Acc_{axis}_{segment}"] = np.nan
            final_df[f"Gyr_{axis}_{segment}"] = np.nan

        continue

    position = processed[segment]["position"]
    rotations = processed[segment]["rotation"]

    acceleration = calculate_acceleration(
        position, dt
    )

    angular_velocity = calculate_angular_velocity(
        rotations, dt
    )

    # Add acceleration columns
    for i, axis in enumerate(["X", "Y", "Z"]):
        final_df[f"Acc_{axis}_{segment}"] = acceleration[:, i]

    # Add angular velocity columns
    for i, axis in enumerate(["X", "Y", "Z"]):
        final_df[f"Gyr_{axis}_{segment}"] = angular_velocity[:, i]

# ==========================================================
# 9. ADD PARTICIPANT METADATA
# ==========================================================

for key, value in PARTICIPANT_INFO.items():
    final_df[key] = value

# ==========================================================
# 10. REORDER COLUMNS
# ==========================================================

measurement_columns = []

for segment in ["Foot", "Shank", "Thigh", "Trunk"]:
    for measurement in ["Acc", "Gyr"]:
        for axis in ["X", "Y", "Z"]:
            measurement_columns.append(
                f"{measurement}_{axis}_{segment}"
            )

metadata_columns = [
    "Participant",
    "Sex",
    "Unable to walk on irregular surface",
    "Musculoskeletal or neurological disease",
    "Age",
    "Weight(kg)",
    "Height(cm)",
    "Leg Length(cm)",
    "class",
]

final_df = final_df[
    measurement_columns + metadata_columns
]

# ==========================================================
# 11. EXPORT
# ==========================================================

final_df.to_csv(
    OUTPUT_FILE,
    index=False
)

print("\nProcessing complete!")
print(f"Output saved to: {OUTPUT_FILE}")
print(f"Rows: {len(final_df)}")
print(f"Columns: {len(final_df.columns)}")