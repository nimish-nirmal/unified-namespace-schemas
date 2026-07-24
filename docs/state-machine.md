# State Machine

**File:** `src/engine/state_machine.py`

The State Machine manages asset operational lifecycle with enforced valid transitions and automatic start sequencing.

---

## Overview

```python
from src.engine.state_machine import StateMachine, AssetState

# Create a state machine for an asset
sm = StateMachine(
    asset_id="PUMP-101",
    initial_state=AssetState.STOPPED,
    start_delay_seconds=3.0,
    on_transition=callback_func
)

# Check current state
print(sm.state)  # AssetState.STOPPED

# Trigger state transition
await sm.transition_to(AssetState.STARTING, trigger="auto_start")
# After 3 seconds, automatically transitions to RUNNING
```

---

## AssetState Enum

Defines all possible operational states:

```python
class AssetState(str, Enum):
    STOPPED = "STOPPED"           # Asset is stopped
    STARTING = "STARTING"         # Asset is starting up
    RUNNING = "RUNNING"           # Asset is running normally
    FAULT = "FAULT"               # Asset is in fault state
    MAINTENANCE = "MAINTENANCE"   # Asset is under maintenance
```

---

## Valid State Transitions

Not all transitions are allowed. The state machine enforces valid transitions:

```python
ALLOWED_TRANSITIONS = {
    AssetState.STOPPED: {AssetState.STARTING, AssetState.MAINTENANCE},
    AssetState.STARTING: {AssetState.RUNNING, AssetState.FAULT, AssetState.STOPPED},
    AssetState.RUNNING: {AssetState.FAULT, AssetState.STOPPED, AssetState.MAINTENANCE},
    AssetState.FAULT: {AssetState.STOPPED, AssetState.MAINTENANCE},
    AssetState.MAINTENANCE: {AssetState.STOPPED},
}
```

### State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> STOPPED
    STOPPED --> STARTING: auto_start / manual
    STARTING --> RUNNING: start_delay_seconds
    STARTING --> STOPPED: manual_stop
    STARTING --> FAULT: fault_injection
    RUNNING --> FAULT: fault_injection
    RUNNING --> STOPPED: manual_stop
    RUNNING --> MAINTENANCE: maintenance_mode
    FAULT --> STOPPED: acknowledge
    FAULT --> MAINTENANCE: maintenance_mode
    MAINTENANCE --> STOPPED: complete
```

---

## Key Methods

### `transition_to(target, trigger="manual", fault_code=None) -> bool`

Attempt a state transition.

```python
# Valid transition
success = await sm.transition_to(AssetState.STARTING, trigger="auto_start")
# Returns: True

# Invalid transition
success = await sm.transition_to(AssetState.RUNNING, trigger="manual")
# From STOPPED, cannot go directly to RUNNING
# Returns: False
```

**Parameters:**
- `target`: Target `AssetState`
- `trigger`: Reason for transition (e.g., `"auto_start"`, `"manual"`, `"fault_injection"`)
- `fault_code`: Optional fault code if transitioning to `FAULT`

**Returns:** `True` if transition was valid and executed, `False` otherwise.

---

### `inject_fault(fault_code="FAULT_GENERIC") -> bool`

Force a transition to `FAULT` state from any running state.

```python
# From RUNNING or STARTING
success = await sm.inject_fault(fault_code="OVERHEAT_001")
# Returns: True
# State transitions to FAULT
```

**Returns:** `True` if transition succeeded, `False` if asset is not in a valid state.

---

### `reset_to_stopped() -> bool`

Reset the state machine to `STOPPED` (acknowledge fault).

```python
# From FAULT or MAINTENANCE
success = await sm.reset_to_stopped()
# Returns: True
# State transitions to STOPPED
```

---

### `get_state_info() -> Dict[str, Any]`

Return current state information.

```python
info = sm.get_state_info()
# Returns:
# {
#     "asset_id": "PUMP-101",
#     "current_state": "RUNNING",
#     "previous_state": "STARTING"
# }
```

---

## Callback Mechanism

The state machine accepts an `on_transition` callback that is invoked on every state change:

```python
def on_transition(asset_id: str, old_state: AssetState, new_state: AssetState, trigger: str):
    print(f"{asset_id}: {old_state.value} -> {new_state.value} ({trigger})")

sm = StateMachine(
    asset_id="PUMP-101",
    on_transition=on_transition
)
```

**Callback signature:**
```python
async def on_transition(
    asset_id: str,
    old_state: AssetState,
    new_state: AssetState,
    trigger: str
) -> None:
    pass
```

---

## Auto-Start Feature

When transitioning to `STARTING`, the state machine automatically schedules a transition to `RUNNING` after a configurable delay:

```python
sm = StateMachine(
    asset_id="PUMP-101",
    start_delay_seconds=3.0
)

# This will automatically transition to RUNNING after 3 seconds
await sm.transition_to(AssetState.STARTING, trigger="auto_start")

# To cancel the auto-start, transition to a different state
await sm.transition_to(AssetState.STOPPED, trigger="manual")
```

---

## Thread Safety

The state machine uses an `asyncio.Lock` to ensure thread-safe state transitions:

```python
async def transition_to(self, target: AssetState, ...) -> bool:
    async with self._lock:
        # State transition logic
        ...
```

---

## Integration with Simulator Engine

The state machine is integrated into the simulator engine via callbacks:

```python
class SimulatorEngine:
    def _on_state_transition(self, asset_id, old_state, new_state, trigger):
        # Update physics state
        physics.set_running(new_state == AssetState.RUNNING)
        
        # Publish state message
        asyncio.create_task(self._publish_state_message(...))
```

---

## Properties

### `state` (read-only)

Current state of the asset.

```python
current = sm.state  # Returns: AssetState.RUNNING
```

---

### `previous_state` (read-only)

Previous state before the last transition.

```python
previous = sm.previous_state  # Returns: AssetState.STARTING
```

---

## Example Usage

```python
import asyncio
from src.engine.state_machine import StateMachine, AssetState

async def main():
    # Create state machine
    sm = StateMachine(
        asset_id="PUMP-101",
        initial_state=AssetState.STOPPED,
        start_delay_seconds=3.0
    )
    
    # Start the asset
    print(f"Current state: {sm.state}")  # STOPPED
    await sm.transition_to(AssetState.STARTING, trigger="auto_start")
    print(f"Current state: {sm.state}")  # STARTING
    
    # Wait for auto-start
    await asyncio.sleep(3.0)
    print(f"Current state: {sm.state}")  # RUNNING
    
    # Inject fault
    await sm.inject_fault(fault_code="OVERHEAT_001")
    print(f"Current state: {sm.state}")  # FAULT
    
    # Acknowledge fault and stop
    await sm.reset_to_stopped()
    print(f"Current state: {sm.state}")  # STOPPED

asyncio.run(main())
```

---

## Performance

- **Transition time:** <1ms per transition
- **Memory:** ~1KB per state machine instance
- **22 assets:** ~22KB total

---

## Troubleshooting

**Issue:** Transition returns `False`  
**Fix:** Check `ALLOWED_TRANSITIONS` to verify the transition is valid

**Issue:** Auto-start not triggering  
**Fix:** Ensure `start_delay_seconds` is set and asset transitions to `STARTING` first

**Issue:** Callback not firing  
**Fix:** Verify `on_transition` is passed to `StateMachine.__init__()` and is async-compatible