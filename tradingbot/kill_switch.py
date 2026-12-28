"""Kill switch: halt paper trading after a drawdown beyond 1.5x the worst tested drawdown."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


DEFAULT_STATE_PATH = Path(".paper_state.json")


@dataclass
class KillSwitchState:
    halted: bool = False
    worst_tested_drawdown: float = 0.0
    kill_threshold: float = 0.0
    peak_equity: float = 0.0
    halt_reason: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class KillSwitch:
    """Close everything and stop new trades until the user restarts.

    Drawdown is measured from the peak equity of the paper account. The halt
    threshold is `kill_switch_mult * worst_tested_drawdown`. A zero tested
    drawdown means the switch never fires from historical evidence alone.
    """

    def __init__(
        self,
        worst_tested_drawdown: float,
        starting_equity: float,
        kill_switch_mult: float = 1.5,
        state: KillSwitchState | None = None,
    ) -> None:
        if worst_tested_drawdown < 0:
            raise ValueError("worst_tested_drawdown must be >= 0")
        self.worst_tested_drawdown = float(worst_tested_drawdown)
        self.kill_switch_mult = float(kill_switch_mult)
        self.threshold = self.kill_switch_mult * self.worst_tested_drawdown
        if state is None:
            self.state = KillSwitchState(
                halted=False,
                worst_tested_drawdown=self.worst_tested_drawdown,
                kill_threshold=self.threshold,
                peak_equity=float(starting_equity),
            )
        else:
            self.state = state
            self.state.worst_tested_drawdown = self.worst_tested_drawdown
            self.state.kill_threshold = self.threshold

    @property
    def halted(self) -> bool:
        return self.state.halted

    def update(self, equity: float) -> bool:
        """Update peak equity. Return True if this update triggers a halt."""
        if self.state.halted:
            return True
        if equity > self.state.peak_equity:
            self.state.peak_equity = float(equity)
        drawdown = self.state.peak_equity - float(equity)
        if self.threshold > 0 and drawdown >= self.threshold:
            self.state.halted = True
            self.state.halt_reason = (
                f"Drawdown {drawdown:.2f} reached {self.kill_switch_mult:.2f}x "
                f"the worst tested drawdown {self.worst_tested_drawdown:.2f} "
                f"(threshold {self.threshold:.2f})."
            )
            return True
        return False

    def restart(self, equity: float | None = None) -> None:
        """Explicit user restart. Trading stays stopped until this is called."""
        self.state.halted = False
        self.state.halt_reason = ""
        if equity is not None:
            self.state.peak_equity = float(equity)

    def save(self, path: str | Path = DEFAULT_STATE_PATH) -> None:
        Path(path).write_text(json.dumps(self.state.to_dict(), indent=2) + "\n")

    @classmethod
    def load(
        cls,
        path: str | Path,
        worst_tested_drawdown: float,
        starting_equity: float,
        kill_switch_mult: float = 1.5,
    ) -> "KillSwitch":
        raw = json.loads(Path(path).read_text())
        state = KillSwitchState(**raw)
        return cls(
            worst_tested_drawdown=worst_tested_drawdown,
            starting_equity=starting_equity,
            kill_switch_mult=kill_switch_mult,
            state=state,
        )


def max_drawdown(equity_curve: list[float] | tuple[float, ...]) -> float:
    peak = float("-inf")
    worst = 0.0
    for equity in equity_curve:
        if equity > peak:
            peak = equity
        worst = max(worst, peak - equity)
    return float(worst)
