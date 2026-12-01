"""Configurable industrial sensor simulator calling the unified PredictionService."""
import random
import threading
import time

from config import DB_PATH
from db import get_connection, now_iso


PROFILES = {
    "healthy": "Healthy operating envelope with gradual tool wear",
    "wearing_tool": "High cumulative tool wear approaching/passing 200 min",
    "overloaded": "Elevated torque spikes and suppressed rotational speed",
    "overheating": "Reduced air-process thermal gap (< 8.6 K) at low speed",
}


class SimulatorManager:
    """Thread-safe background sensor simulator with start/pause/resume/stop and machine selection."""

    def __init__(self, prediction_service, db_path=DB_PATH):
        self.prediction_service = prediction_service
        self.db_path = db_path
        self._lock = threading.Lock()
        self._thread = None
        self._stop_event = threading.Event()
        self._status = "stopped"  # stopped | running | paused
        self._interval = 2.0
        self._target_machine = "ALL"
        self._machine_state = {}
        self._last_tick_at = None

    def _get_sim_machines(self) -> list[dict]:
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT machine_id, type, profile FROM machines WHERE is_simulated = 1 AND status = 'active' ORDER BY machine_id"
            ).fetchall()
            return [dict(r) for r in rows]

    def _generate_reading(self, machine_id: str, mtype: str, profile: str) -> dict:
        st = self._machine_state.setdefault(
            machine_id,
            {
                "wear": float(random.randint(15, 130)) if profile != "wearing_tool" else float(random.randint(180, 215)),
                "air": 300.0 + random.gauss(0, 0.8),
            },
        )

        # Tool wear progression
        wear_step = random.uniform(2.0, 5.5) if profile != "wearing_tool" else random.uniform(3.0, 7.0)
        st["wear"] += wear_step
        if st["wear"] > 250.0:
            st["wear"] = float(random.randint(0, 20)) if profile != "wearing_tool" else float(random.randint(150, 185))

        st["air"] = 0.90 * st["air"] + 0.10 * 300.0 + random.gauss(0, 0.5)
        air_k = round(min(max(st["air"], 294.0), 305.5), 1)

        if profile == "overheating":
            # Low thermal gap (< 8.6 K) + low speed (< 1380 rpm)
            air_k = round(random.uniform(301.5, 304.2), 1)
            proc_k = round(air_k + random.uniform(7.2, 8.5), 1)
            speed = round(random.uniform(1220, 1365))
            torque = round(random.uniform(42.0, 56.0), 1)
        elif profile == "overloaded":
            proc_k = round(air_k + 10.0 + random.gauss(0, 0.5), 1)
            speed = round(random.uniform(1180, 1420))
            torque = round(random.uniform(56.0, 73.0), 1)
        elif profile == "wearing_tool":
            proc_k = round(air_k + 10.0 + random.gauss(0, 0.5), 1)
            speed = round(random.gauss(1480, 110))
            torque = round(42.0 - (speed - 1540.0) * 0.03 + random.gauss(0, 4.5), 1)
        else:  # healthy
            proc_k = round(air_k + 10.2 + random.gauss(0, 0.4), 1)
            speed = round(random.gauss(1560, 120))
            torque = round(40.0 - (speed - 1540.0) * 0.03 + random.gauss(0, 4.0), 1)
            # Occasional realistic 5% load fluctuation
            if random.random() < 0.05:
                torque += random.uniform(8, 16)
                speed -= random.uniform(80, 160)

        speed = round(min(max(speed, 1168), 2886))
        torque = round(min(max(torque, 3.8), 76.6), 1)

        return {
            "machine_id": machine_id,
            "type": mtype,
            "temp_unit": "K",
            "air_temperature": air_k,
            "process_temperature": proc_k,
            "rotational_speed": speed,
            "torque": torque,
            "tool_wear": round(st["wear"], 1),
        }

    def tick_once(self, target_machine: str | None = None) -> list[dict]:
        """Generate one simulated reading per active simulated machine (or selected machine)."""
        machines = self._get_sim_machines()
        target = target_machine or self._target_machine
        if target and target != "ALL":
            machines = [m for m in machines if m["machine_id"] == target]

        results = []
        for m in machines:
            payload = self._generate_reading(m["machine_id"], m["type"], m.get("profile", "healthy"))
            res, status_code = self.prediction_service.analyze_and_store(
                payload, is_simulated=True, source="simulated", persist=True
            )
            if status_code == 200:
                results.append(res)

        with self._lock:
            self._last_tick_at = now_iso()
        return results

    def _run_loop(self):
        while not self._stop_event.is_set():
            with self._lock:
                status = self._status
                interval = self._interval
                target = self._target_machine

            if status == "running":
                try:
                    self.tick_once(target)
                except Exception as exc:
                    print(f"[Simulator] Error in tick: {exc}")

            # Wait in small slices so stop/interval changes react quickly
            waited = 0.0
            while waited < interval and not self._stop_event.is_set():
                time.sleep(0.25)
                waited += 0.25

    def start(self, machine_id: str | None = None, interval: float | None = None) -> dict:
        with self._lock:
            if machine_id is not None:
                self._target_machine = str(machine_id)
            if interval is not None:
                self._interval = min(max(float(interval), 1.0), 10.0)
            self._status = "running"
            if self._thread is None or not self._thread.is_alive():
                self._stop_event.clear()
                self._thread = threading.Thread(target=self._run_loop, daemon=True)
                self._thread.start()
        return self.get_status()

    def pause(self) -> dict:
        with self._lock:
            if self._status == "running":
                self._status = "paused"
        return self.get_status()

    def resume(self) -> dict:
        with self._lock:
            if self._status == "paused":
                self._status = "running"
            elif self._status == "stopped":
                self._status = "running"
                if self._thread is None or not self._thread.is_alive():
                    self._stop_event.clear()
                    self._thread = threading.Thread(target=self._run_loop, daemon=True)
                    self._thread.start()
        return self.get_status()

    def stop(self) -> dict:
        with self._lock:
            self._status = "stopped"
            self._stop_event.set()
        return self.get_status()

    def configure(self, machine_id: str | None = None, interval: float | None = None) -> dict:
        with self._lock:
            if machine_id is not None:
                self._target_machine = str(machine_id)
            if interval is not None:
                self._interval = min(max(float(interval), 1.0), 10.0)
        return self.get_status()

    def set_machine_profile(self, machine_id: str, profile: str) -> bool:
        if profile not in PROFILES:
            return False
        with get_connection(self.db_path) as conn:
            conn.execute(
                "UPDATE machines SET profile = ?, updated_at = ? WHERE machine_id = ?",
                (profile, now_iso(), machine_id),
            )
            conn.commit()
        return True

    def get_status(self) -> dict:
        with self._lock:
            return {
                "status": self._status,
                "interval_sec": self._interval,
                "target_machine": self._target_machine,
                "last_tick_at": self._last_tick_at,
                "available_profiles": PROFILES,
                "is_simulated": True,
                "notice": "SIMULATED DATA — demonstration stream only; not connected to live physical PLC/MQTT hardware.",
            }
