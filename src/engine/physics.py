# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Physics simulation engine for industrial asset telemetry.

Computes 1-second differential steps for sensor values. Calculates exponential
heat buildup when running, temperature cooling when stopped, and adds Gaussian
sensor noise based on profile specifications.
"""

# <===> System Libraries <===> #
from __future__ import annotations
import os
import math
import logging
import random
from typing import Any, Dict, List, Optional, Tuple

# <===> Application Libraries <===> #
import yaml

logger = logging.getLogger(__name__)

CONFIG_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "config")
DEFAULT_PROFILES_PATH = os.path.join(CONFIG_DIR, "physics_profiles.yaml")


class SensorChannel:
    """Represents a single simulated sensor channel with noise injection."""

    def __init__(self, name: str, unit: str, noise_std_dev: float, baseline: Optional[float] = None):
        self.name = name
        self.unit = unit
        self.noise_std_dev = noise_std_dev
        self.baseline = baseline
        self._value: float = baseline if baseline is not None else 0.0

    @property
    def value(self) -> float:
        return self._value

    def set_value(self, raw: float) -> None:
        """Set the raw computed value before noise injection."""
        self._value = raw

    def read_with_noise(self) -> float:
        """Return value with Gaussian noise applied."""
        return round(random.gauss(self._value, self.noise_std_dev), 4)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "unit": self.unit,
            "value": self.read_with_noise(),
        }


class PhysicsInstance:
    """Runtime physics simulation state for a single asset.

    Manages thermal dynamics, sensor channels, and fault conditions.
    """

    def __init__(
        self,
        profile: Dict[str, Any],
        initial_temp: Optional[float] = None,
    ):
        self.profile = profile
        baseline = profile.get("baseline", {})
        limits = profile.get("operating_limits", {})
        thermal = profile.get("thermal", {})

        # Baseline values
        self.ambient_temp_c: float = baseline.get("ambient_temp_c", 22.0)
        self.target_temp_c: float = thermal.get("target_operating_temp_c", 60.0)

        # Thermal dynamics
        self.heat_buildup_rate: float = thermal.get("heat_buildup_rate", 0.05)
        self.cool_down_rate: float = thermal.get("cool_down_rate", 0.02)

        # Current temperature state
        self.current_temp_c: float = initial_temp if initial_temp is not None else self.ambient_temp_c

        # Operating limits
        self.warning_temp_c: float = limits.get("warning_temp_c", 75.0)
        self.max_temp_c: float = limits.get("max_temp_c", 85.0)
        self.warning_vibration_mms: float = limits.get("warning_vibration_mms", 4.5)
        self.max_vibration_mms: float = limits.get("max_vibration_mms", 10.0)

        # RPM state
        self.target_rpm: float = float(baseline.get("rpm", 0))
        self.current_rpm: float = 0.0

        # Sensor channels
        self.sensors: Dict[str, SensorChannel] = {}
        sensor_cfgs = profile.get("sensors", [])
        for scfg in sensor_cfgs:
            channel = SensorChannel(
                name=scfg["name"],
                unit=scfg.get("unit", ""),
                noise_std_dev=scfg.get("noise_std_dev", 0.0),
                baseline=scfg.get("baseline"),
            )
            # Pre-populate channel values from baseline if given
            if channel.baseline is not None:
                channel.set_value(channel.baseline)
            self.sensors[channel.name] = channel

        # Fault injection state
        self.fault_active: bool = False
        self.fault_type: Optional[str] = None
        self._tick_counter: int = 0
        self._is_running: bool = False

        # Vibration baseline accumulation
        self._vibration_base: float = 2.0

    def set_running(self, running: bool) -> None:
        """Update operational state (affects thermal dynamics)."""
        self._is_running = running

    def inject_fault(self, fault_type: str) -> None:
        """Inject a fault condition into the simulation.

        Supported fault types: bearing_wear, overheat, cavitation
        """
        self.fault_active = True
        self.fault_type = fault_type
        logger.info("Fault injected: %s", fault_type)

    def clear_fault(self) -> None:
        """Clear any active fault condition."""
        self.fault_active = False
        self.fault_type = None
        logger.info("Fault cleared")

    def step(self, dt: float = 1.0) -> Dict[str, Any]:
        """Advance physics simulation by one time step (default 1 second).

        Updates temperature, RPM ramp, and all sensor channels.
        Returns a dict of {sensor_name: {value, unit}} with noise applied.
        """
        self._tick_counter += 1

        # RPM ramp: smooth transition toward target
        if self._is_running:
            self.current_rpm += (self.target_rpm - self.current_rpm) * min(1.0, dt * 0.1)
        else:
            self.current_rpm *= max(0.0, 1.0 - dt * 0.05)

        # Thermal dynamics: exponential heat buildup / cool down
        if self._is_running:
            temp_diff = self.target_temp_c - self.current_temp_c
            self.current_temp_c += temp_diff * self.heat_buildup_rate * dt
        else:
            temp_diff = self.ambient_temp_c - self.current_temp_c
            self.current_temp_c += temp_diff * self.cool_down_rate * dt

        # Apply fault effects to temperature
        if self.fault_active:
            if self.fault_type == "overheat":
                self.current_temp_c += 2.0 * dt  # Rapid overheating
            elif self.fault_type == "bearing_wear":
                self._vibration_base += 0.15 * dt  # Increasing vibration
            elif self.fault_type == "cavitation":
                # Pressure instability
                self.current_rpm *= (1.0 - 0.02 * dt)

        # Update sensor channel raw values
        results = {}
        for name, channel in self.sensors.items():
            raw = self._compute_sensor_value(name)
            channel.set_value(raw)
            results[name] = {
                "value": channel.read_with_noise(),
                "unit": channel.unit,
            }

        return results

    def _compute_sensor_value(self, sensor_name: str) -> float:
        """Compute the raw (pre-noise) value for a given sensor."""
        if sensor_name == "temperature":
            return self.current_temp_c
        elif sensor_name in ("vibration",):
            base = self._vibration_base
            # Vibration increases with RPM
            rpm_ratio = self.current_rpm / max(self.target_rpm, 1.0)
            return base * max(0.1, rpm_ratio)
        elif sensor_name in ("pressure", "fill_pressure"):
            channel = self.sensors.get(sensor_name)
            baseline = channel.baseline if channel and channel.baseline is not None else 5.0
            # Pressure correlates with RPM
            rpm_ratio = self.current_rpm / max(self.target_rpm, 1.0)
            pressure = baseline * max(0.1, rpm_ratio)
            if self.fault_active and self.fault_type == "cavitation":
                pressure *= (0.5 + 0.5 * math.sin(self._tick_counter * 0.5))
            return pressure
        elif sensor_name == "speed":
            return self.current_rpm
        else:
            channel = self.sensors.get(sensor_name)
            if channel and channel.baseline is not None:
                return channel.baseline
            return 0.0

    def get_status(self) -> Dict[str, Any]:
        """Return current status snapshot for monitoring."""
        return {
            "current_temp_c": round(self.current_temp_c, 2),
            "current_rpm": round(self.current_rpm, 1),
            "target_rpm": self.target_rpm,
            "fault_active": self.fault_active,
            "fault_type": self.fault_type,
            "is_running": self._is_running,
        }


def load_physics_profiles(path: Optional[str] = None) -> Dict[str, Any]:
    """Load physics simulation profiles from YAML config.

    Args:
        path: Path to physics_profiles.yaml. If None, uses default location.

    Returns:
        Dictionary of profile_name -> profile_config.
    """
    resolved_path = path or DEFAULT_PROFILES_PATH

    if not os.path.exists(resolved_path):
        logger.error("Physics profiles file not found: %s", resolved_path)
        raise FileNotFoundError(f"Physics profiles file not found: {resolved_path}")

    with open(resolved_path, "r") as fh:
        data = yaml.safe_load(fh)

    profiles = data.get("profiles", {})
    logger.info("Loaded %d physics profiles", len(profiles))
    return profiles