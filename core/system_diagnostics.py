# core/system_diagnostics.py
from __future__ import annotations
from pathlib import Path
import json
import datetime as _dt

class _Diagnostics:
    """
    Diagnostics minimal :
    - diagnostics.log_motor_operation(event, **kwargs)
    - diagnostics.log(event, **kwargs)  (générique)
    - diagnostics(..., **kwargs)        (appel direct)
    Écrit en NDJSON dans logs/diagnostics_*.log si possible.
    """
    def __init__(self, base_dir: str = "logs") -> None:
        try:
            Path(base_dir).mkdir(parents=True, exist_ok=True)
            ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            self._path = Path(base_dir) / f"diagnostics_{ts}.log"
        except Exception:
            self._path = None  # no-op si impossible

    def __call__(self, event: str, **kwargs) -> None:
        self.log(event, **kwargs)

    def log(self, event: str, **kwargs) -> None:
        if not self._path:
            return
        line = {
            "ts": _dt.datetime.now().isoformat(timespec="seconds"),
            "event": event,
            "data": kwargs,
        }
        try:
            with self._path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        except Exception:
            pass  # rester silencieux en dernier recours

    # API spécifique appelée par moteur.py
    def log_motor_operation(self, event: str, **kwargs) -> None:
        self.log(f"motor::{event}", **kwargs)

# instance exportée
diagnostics = _Diagnostics()
