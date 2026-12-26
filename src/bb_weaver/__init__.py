"""Blackboard Weaver (bb-weaver).

Deterministic graph resurrection, entity-drift reconciliation, ID repair,
cross-document value-conflict detection, and synthesis-survival pinning for
Irys Stateful Swarms snapshots and @iqidis/blackboard-mcp state files.
"""

from .pipeline import weave_blackboard, audit_blackboard, WeaveOptions

__all__ = ["weave_blackboard", "audit_blackboard", "WeaveOptions"]
__version__ = "0.1.0"
