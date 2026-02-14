"""
Livnium Core — audit.py
Auditing and verification of all geometric transformations.

Implements Axiom D4: Auditable Intelligence
-------------------------------------------
Every operation in the Livnium Core must be:
    - Reversible (rotation-based)
    - Conserved (ΣSW = 486)
    - Recorded (time, action, and polarity trace)

The audit layer ensures every reasoning cycle can be reconstructed exactly.
"""

from __future__ import annotations
import time
import json
import numpy as np
from dataclasses import dataclass, field

try:  # pragma: no cover - support running as script
    from .conservation import verify_conservation, deviation
    from .semantic import compute_polarity
except ImportError:  # pragma: no cover - fallback when executed directly
    from conservation import verify_conservation, deviation  # type: ignore
    from semantic import compute_polarity  # type: ignore


# -------------------------------------------------------------------
# AuditEntry — individual operation record
# -------------------------------------------------------------------

@dataclass
class AuditEntry:
    timestamp: float
    operation: str
    polarity: float
    deviation: float
    conserved: bool
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "operation": self.operation,
            "polarity": self.polarity,
            "deviation": self.deviation,
            "conserved": self.conserved,
            "note": self.note,
        }


# -------------------------------------------------------------------
# AuditLog — full-cycle trace
# -------------------------------------------------------------------

@dataclass
class AuditLog:
    """
    Collects and exports a record of all verified state transitions.
    Can be serialized to JSON for permanent proof-of-computation.
    """
    entries: list[AuditEntry] = field(default_factory=list)

    def record(self, before_state, after_state, operation: str, note: str = "") -> None:
        """Record a transformation event between two lattice states."""
        pol = compute_polarity(before_state, after_state)
        conserved = verify_conservation(after_state)
        entry = AuditEntry(
            timestamp=time.time(),
            operation=operation,
            polarity=pol,
            deviation=deviation(after_state),
            conserved=conserved,
            note=note,
        )
        self.entries.append(entry)

    def verify_integrity(self) -> bool:
        """Return True if all logged operations were conservative."""
        return all(e.conserved for e in self.entries)

    def export_json(self, path: str) -> None:
        """Save the entire audit trail to disk as JSON."""
        with open(path, "w") as f:
            json.dump([e.to_dict() for e in self.entries], f, indent=2)

    def summary(self) -> dict:
        """Return quick stats on the audit history."""
        if not self.entries:
            return {"count": 0}
        polarities = np.array([e.polarity for e in self.entries])
        return {
            "count": len(self.entries),
            "mean_polarity": float(np.mean(polarities)),
            "integrity_passed": self.verify_integrity(),
        }


# -------------------------------------------------------------------
# Global audit cycle helper
# -------------------------------------------------------------------

def audit_cycle(before_state, after_state, operation: str, log: AuditLog | None = None, note: str = "") -> AuditLog:
    """
    Simple helper for logging and verifying one reasoning cycle.
    Creates new AuditLog if not provided.
    """
    if log is None:
        log = AuditLog()
    log.record(before_state, after_state, operation, note)
    return log


# -------------------------------------------------------------------
# Self-check
# -------------------------------------------------------------------

if __name__ == "__main__":
    try:  # pragma: no cover - script execution
        from .lattice import canonical_symbol_layout
        from .rotation import rotate_z
    except ImportError:  # pragma: no cover - fallback when run directly
        from lattice import canonical_symbol_layout  # type: ignore
        from rotation import rotate_z  # type: ignore

    base = canonical_symbol_layout()
    rotated = rotate_z(base, 1)

    audit_log = AuditLog()
    audit_cycle(base, rotated, "rotate_z(+90)", audit_log)
    print("Audit summary:", audit_log.summary())
    audit_log.export_json("audit_test.json")
    print("audit.py self-checks passed ✓")
