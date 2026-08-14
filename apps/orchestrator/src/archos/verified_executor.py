from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar


SnapshotT = TypeVar("SnapshotT")
SnapshotT_co = TypeVar("SnapshotT_co", covariant=True)
ResultT = TypeVar("ResultT")


class CheckpointConnector(Protocol[SnapshotT_co]):
    def create_checkpoint(self, operation_id: str) -> str: ...

    def rollback(self, checkpoint_id: str) -> SnapshotT_co: ...


@dataclass(frozen=True)
class VerifiedExecutionOutcome(Generic[ResultT, SnapshotT]):
    result: ResultT
    checkpoint_id: str
    verification_passed: bool
    verification_details: tuple[str, ...]
    rollback_snapshot: SnapshotT | None


def execute_checkpointed(
    *,
    connector: CheckpointConnector[SnapshotT],
    operation_id: str,
    execute: Callable[[str], ResultT],
    verify: Callable[[ResultT], tuple[bool, tuple[str, ...]]],
) -> VerifiedExecutionOutcome[ResultT, SnapshotT]:
    """Shared connector-agnostic checkpoint, execute, verify, and rollback behavior."""
    checkpoint_id = connector.create_checkpoint(operation_id)
    result = execute(checkpoint_id)
    passed, details = verify(result)
    rollback_snapshot = None if passed else connector.rollback(checkpoint_id)
    return VerifiedExecutionOutcome(
        result=result,
        checkpoint_id=checkpoint_id,
        verification_passed=passed,
        verification_details=details,
        rollback_snapshot=rollback_snapshot,
    )
