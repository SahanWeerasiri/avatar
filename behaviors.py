import random
import time
from logger import debug_log


class BehaviorManager:
    """
    Simplified autonomous state controller for the 2D desktop avatar.

    Rules:
    - Default: Sleep quietly in the bottom-left corner (no wandering).
    - On user interaction: Wake up, stay put (idle/happy), then return to sleep
      after 20s of no interaction.
    - On reminder: Wake up, walk out once into view, stand idle until the user
      responds, then walk back to the corner and sleep.
    - The avatar NEVER wanders on its own.
    """

    def __init__(self, character):
        self.character = character
        self.walk_speed = 80.0  # px/s
        self.direction = -1     # 1 = right, -1 = left

        # Modes:
        # "sleeping_corner"      : asleep in bottom-left corner
        # "active"               : awake due to user interaction (stationary)
        # "walking_for_reminder" : walking out once to show a reminder
        # "waiting_reminder"     : idle in view, waiting for user to click
        # "returning_to_corner"  : walking back to corner to sleep
        self.mode = "returning_to_corner"
        self.awake_time_left = 0.0

        # Start by walking to bottom-left corner to sleep
        self.character.state = "walk"
        self.character.facing_right = False
        self.direction = -1
        debug_log("BEHAVIOR", "BehaviorManager initialized. Walking to bottom-left corner to sleep.")

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def wake_up(self, duration=20.0, reason="user"):
        """Wake up due to user interaction. Stays put; no wandering."""
        prev = self.mode
        self.mode = "active"
        self.awake_time_left = duration
        self.character.state = "happy" if reason == "user" else "idle"
        debug_log(
            "BEHAVIOR",
            f"wake_up: '{prev}' -> 'active' (reason='{reason}', duration={duration:.1f}s)"
        )

    def wake_up_for_reminder(self, current_x=0.0, min_x=0.0):
        """Walk out once to show the reminder, then stay idle until dismissed."""
        prev = self.mode
        reminder_target_x = min_x + 180.0

        if current_x >= reminder_target_x - 30.0:
            # Already in view — just stand idle
            self.mode = "waiting_reminder"
            self.character.state = "idle"
            self.character.facing_right = True
            debug_log("BEHAVIOR", f"Reminder: already in view (x={current_x:.1f}). Standing idle.")
        else:
            # Walk out into view
            self.mode = "walking_for_reminder"
            self.character.state = "walk"
            self.direction = 1
            self.character.facing_right = True
            debug_log("BEHAVIOR", f"Reminder: '{prev}' -> 'walking_for_reminder' (target x={reminder_target_x:.1f})")

    def on_reminder_dismissed(self):
        """User handled the reminder → go back to corner and sleep."""
        prev = self.mode
        self.mode = "returning_to_corner"
        self.character.state = "walk"
        self.character.facing_right = False
        self.direction = -1
        debug_log("BEHAVIOR", f"Reminder dismissed: '{prev}' -> 'returning_to_corner'")

    def send_to_sleep(self):
        """Immediately send the avatar back to the corner to sleep."""
        prev = self.mode
        self.mode = "returning_to_corner"
        self.character.state = "walk"
        self.character.facing_right = False
        self.direction = -1
        debug_log("BEHAVIOR", f"send_to_sleep: '{prev}' -> 'returning_to_corner'")

    def set_state(self, new_state, duration=None, *args, **kwargs):
        """Compatibility shim for external state setting."""
        old = self.character.state
        self.character.state = new_state

        if new_state in ("idle", "happy"):
            self.mode = "active"
            self.awake_time_left = duration or 20.0
        elif new_state == "walk":
            # Only legitimate walking is reminder-related; treat as active otherwise
            self.mode = "active"
            self.awake_time_left = duration or 20.0
        elif new_state == "sleep":
            self.mode = "sleeping_corner"
        elif new_state in ("dragged", "falling"):
            self.mode = "active"
            self.awake_time_left = 30.0

        debug_log("BEHAVIOR", f"set_state: '{old}' -> '{new_state}', mode='{self.mode}'")

    # ------------------------------------------------------------------ #
    # Update loop
    # ------------------------------------------------------------------ #

    def update(self, dt, current_x, min_x, max_x):
        # Dragging or falling overrides behavior
        if self.character.state in ("dragged", "falling"):
            return 0.0

        corner_target_x = min_x + 25.0

        # --- Asleep in corner ---
        if self.mode == "sleeping_corner":
            self.character.state = "sleep"
            return 0.0

        # --- Walking out for reminder ---
        if self.mode == "walking_for_reminder":
            reminder_target_x = min_x + 180.0
            self.character.state = "walk"
            self.direction = 1
            self.character.facing_right = True

            speed = self.walk_speed * 1.3
            dx = speed * dt
            next_x = current_x + dx

            if next_x >= reminder_target_x:
                self.mode = "waiting_reminder"
                self.character.state = "idle"
                self.character.facing_right = True
                debug_log("BEHAVIOR", f"Arrived at reminder position (x={next_x:.1f}). Idle.")
                return float(reminder_target_x - current_x)

            return dx

        # --- Returning to corner ---
        if self.mode == "returning_to_corner":
            self.character.state = "walk"
            self.direction = -1
            self.character.facing_right = False

            dx = -self.walk_speed * dt
            next_x = current_x + dx

            if next_x <= corner_target_x:
                self.mode = "sleeping_corner"
                self.character.state = "sleep"
                debug_log("BEHAVIOR", f"Arrived in corner (x={next_x:.1f}). Sleeping 💤")
                return float(corner_target_x - current_x)

            return dx

        # --- Waiting for reminder dismissal ---
        if self.mode == "waiting_reminder":
            self.character.state = "idle"
            return 0.0

        # --- Active (user-interaction) mode: stationary, no wandering ---
        if self.mode == "active":
            self.awake_time_left -= dt
            if self.awake_time_left <= 0:
                debug_log("BEHAVIOR", "Interaction timeout. Returning to corner.")
                self.send_to_sleep()
                return 0.0

            # Keep whatever interactive state the character is in
            # (happy/idle) — never self-initiate walking.
            if self.character.state not in ("happy", "idle"):
                self.character.state = "idle"

            return 0.0

        return 0.0