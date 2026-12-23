
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ActionResultReference:
    source_action_id: str
    output_key: str

    def __post_init__(self):
        if (
            not isinstance(self.source_action_id, str)
            or not self.source_action_id.strip()
        ):
            raise ValueError(
                "source_action_id must be a non-empty string."
            )

        if (
            not isinstance(self.output_key, str)
            or not self.output_key.strip()
        ):
            raise ValueError(
                "output_key must be a non-empty string."
            )

@dataclass(frozen=True)
class PlannedAction:
    name: str
    parameters: dict[str, Any] = field(default_factory=dict)
    action_id: str | None = None
    depends_on: tuple[str, ...] = ()
    description: str = ""
    result_references: dict[str, ActionResultReference] = field(
        default_factory=dict
    )


@dataclass(frozen=True)
class ActionPlan:
    actions: list[PlannedAction] = field(default_factory=list)
    requires_clarification: bool = False
    clarification_question: str | None = None
    errors: tuple[str, ...] = ()
