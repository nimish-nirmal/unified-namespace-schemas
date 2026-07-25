# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""Unit tests for the physics simulation engine."""

from __future__ import annotations

import pytest
from src.engine.physics import SensorChannel, PhysicsInstance, load_physics_profiles


# ---------- SensorChannel Tests ----------


class TestSensorChannel:
    """Tests for the SensorChannel class."""

    def test_init_with_baseline(self):
        channel = SensorChannel("temperature", "°C", 0.5, baseline=60.0)
        assert channel.name == "temperature"
        assert channel.unit == "°C"
        assert channel.noise_std_dev == 0.5
        assert channel.baseline == 60.0
        assert channel.value == 60.0

    def test_init_without_baseline(self):
        channel = SensorChannel("vibration", "mm/s", 0.1)
        assert channel.value == 0.0
        assert channel.baseline is None

    def test_set_value(self):
        channel = SensorChannel("pressure", "bar", 0.05, baseline=5.0)
        channel.set_value(7.5)
        assert channel.value == 7.5

    def test_read_with_noise_returns_float(self):
        channel = SensorChannel("temperature", "°C", 0.5, baseline=60.0)
        channel.set_value(60.0)
        result = channel.read_with_noise()
        assert isinstance(result, float)
        # With std_dev=0.5, 99.7% of values should be within 60 ± 1.5
        assert 58.0 <= result <= 62.0

    def test_read_with_noise_zero_std_dev(self):
        channel = SensorChannel("temperature", "°C", 0.0, baseline=60.0)
        channel.set_value(60.0)
        result = channel.read_with_noise()
        assert result == 60.0

    def test_to_dict(self):
        channel = SensorChannel("temperature", "°C", 0.0, baseline=60.0)
        channel.set_value(60.0)
        d = channel.to_dict()
        assert d["name"] == "temperature"
        assert d["unit"] == "°C"
        assert d["value"] == 60.0


# ---------- PhysicsInstance Tests ----------


SAMPLE_PROFILE = {
    "baseline": {
        "ambient_temp_c": 22.0,
        "rpm": 1500,
    },
    "thermal": {
        "target_operating_temp_c": 60.0,
        "heat_buildup_rate": 0.05,
        "cool_down_rate": 0.02,
    },
    "operating_limits": {
        "warning_temp_c": 75.0,
        "max_temp_c": 85.0,
        "warning_vibration_mms": 4.5,
        "max_vibration_mms": 10.0,
    },
    "sensors": [
        {"name": "temperature", "unit": "°C", "noise_std_dev": 0.5, "baseline": 22.0},
        {"name": "vibration", "unit": "mm/s", "noise_std_dev": 0.1, "baseline": 2.0},
        {"name": "pressure", "unit": "bar", "noise_std_dev": 0.05, "baseline": 5.0},
        {"name": "speed", "unit": "RPM", "noise_std_dev": 10.0, "baseline": 0.0},
    ],
}


class TestPhysicsInstance:
    """Tests for the PhysicsInstance class."""

    def test_init_with_profile(self):
        physics = PhysicsInstance(SAMPLE_PROFILE)
        assert physics.ambient_temp_c == 22.0
        assert physics.target_temp_c == 60.0
        assert physics.heat_buildup_rate == 0.05
        assert physics.cool_down_rate == 0.02
        assert physics.current_temp_c == 22.0
        assert physics.target_rpm == 1500
        assert physics.current_rpm == 0.0
        assert physics.fault_active is False
        assert physics.fault_type is None
        assert len(physics.sensors) == 4

    def test_init_with_initial_temp(self):
        physics = PhysicsInstance(SAMPLE_PROFILE, initial_temp=40.0)
        assert physics.current_temp_c == 40.0

    def test_set_running(self):
        physics = PhysicsInstance(SAMPLE_PROFILE)
        assert physics._is_running is False
        physics.set_running(True)
        assert physics._is_running is True
        physics.set_running(False)
        assert physics._is_running is False

    def test_inject_fault(self):
        physics = PhysicsInstance(SAMPLE_PROFILE)
        physics.inject_fault("bearing_wear")
        assert physics.fault_active is True
        assert physics.fault_type == "bearing_wear"

    def test_clear_fault(self):
        physics = PhysicsInstance(SAMPLE_PROFILE)
        physics.inject_fault("overheat")
        assert physics.fault_active is True
        physics.clear_fault()
        assert physics.fault_active is False
        assert physics.fault_type is None

    def test_step_when_stopped_temp_towards_ambient(self):
        """When stopped, temperature should trend toward ambient."""
        physics = PhysicsInstance(SAMPLE_PROFILE, initial_temp=50.0)
        physics.set_running(False)
        result = physics.step(dt=1.0)
        # Temperature should decrease toward ambient (22°C)
        assert physics.current_temp_c < 50.0
        assert physics.current_temp_c > 22.0
        assert "temperature" in result
        assert "vibration" in result
        assert "pressure" in result
        assert "speed" in result

    def test_step_when_running_temp_towards_target(self):
        """When running, temperature should trend toward target (60°C)."""
        physics = PhysicsInstance(SAMPLE_PROFILE, initial_temp=22.0)
        physics.set_running(True)
        result = physics.step(dt=1.0)
        # Temperature should increase toward target (60°C)
        assert physics.current_temp_c > 22.0
        assert physics.current_temp_c <= 60.0

    def test_step_rpm_ramp_up(self):
        """RPM should ramp up toward target when running."""
        physics = PhysicsInstance(SAMPLE_PROFILE)
        physics.set_running(True)
        physics.step(dt=1.0)
        assert physics.current_rpm > 0.0
        assert physics.current_rpm <= physics.target_rpm

    def test_step_rpm_ramp_down(self):
        """RPM should ramp down toward zero when stopped."""
        physics = PhysicsInstance(SAMPLE_PROFILE)
        physics.set_running(True)
        physics.step(dt=10.0)  # Run for a while
        assert physics.current_rpm > 0.0
        physics.set_running(False)
        physics.step(dt=10.0)  # Stop for a while
        assert physics.current_rpm < physics.target_rpm

    def test_fault_overheat_increases_temp(self):
        """Overheat fault should rapidly increase temperature."""
        physics = PhysicsInstance(SAMPLE_PROFILE, initial_temp=60.0)
        physics.set_running(True)
        physics.inject_fault("overheat")
        physics.step(dt=1.0)
        assert physics.current_temp_c > 60.0

    def test_fault_bearing_wear_increases_vibration(self):
        """Bearing wear fault should increase vibration baseline."""
        physics = PhysicsInstance(SAMPLE_PROFILE)
        physics.set_running(True)
        physics.inject_fault("bearing_wear")
        initial_vibration = physics._vibration_base
        physics.step(dt=10.0)
        assert physics._vibration_base > initial_vibration

    def test_fault_cavitation_reduces_rpm(self):
        """Cavitation fault should reduce RPM."""
        physics = PhysicsInstance(SAMPLE_PROFILE)
        physics.set_running(True)
        physics.step(dt=10.0)  # Get RPM up
        rpm_before = physics.current_rpm
        physics.inject_fault("cavitation")
        physics.step(dt=10.0)
        assert physics.current_rpm < rpm_before

    def test_get_status(self):
        """get_status should return a snapshot of current state."""
        physics = PhysicsInstance(SAMPLE_PROFILE)
        physics.set_running(True)
        physics.step(dt=1.0)
        status = physics.get_status()
        assert "current_temp_c" in status
        assert "current_rpm" in status
        assert "target_rpm" in status
        assert "fault_active" in status
        assert "fault_type" in status
        assert "is_running" in status
        assert status["is_running"] is True

    def test_step_returns_dict_with_expected_keys(self):
        """step() should return a dict with value and unit for each sensor."""
        physics = PhysicsInstance(SAMPLE_PROFILE)
        physics.set_running(True)
        result = physics.step(dt=1.0)
        for sensor_name in ("temperature", "vibration", "pressure", "speed"):
            assert sensor_name in result
            assert "value" in result[sensor_name]
            assert "unit" in result[sensor_name]
            assert isinstance(result[sensor_name]["value"], float)
            assert isinstance(result[sensor_name]["unit"], str)

    def test_unknown_sensor_returns_zero(self):
        """_compute_sensor_value should return 0.0 for unknown sensors."""
        physics = PhysicsInstance(SAMPLE_PROFILE)
        value = physics._compute_sensor_value("nonexistent_sensor")
        assert value == 0.0


# ---------- load_physics_profiles Tests ----------


class TestLoadPhysicsProfiles:
    """Tests for the load_physics_profiles function."""

    def test_load_returns_dict(self):
        """Should load profiles from the default config file."""
        profiles = load_physics_profiles()
        assert isinstance(profiles, dict)
        assert len(profiles) > 0

    def test_load_raises_on_missing_file(self):
        """Should raise FileNotFoundError for missing file."""
        with pytest.raises(FileNotFoundError):
            load_physics_profiles(path="/nonexistent/path.yaml")