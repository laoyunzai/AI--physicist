from dataclasses import asdict, dataclass
from enum import Enum


class ExperimentStage(str, Enum):
    PRELIMINARY = "preliminary"
    PARAMETER_TUNING = "parameter_tuning"
    RESEARCH_AGENDA = "research_agenda"
    ABLATION = "ablation"
    REPLICATION = "replication"
    AGGREGATION = "aggregation"


@dataclass(frozen=True)
class ExperimentNode:
    node_id: str
    parent_id: str | None
    stage: ExperimentStage
    status: str
    plan: str
    metrics: dict
    artifacts: list[str]
    verification_passed: bool | None

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["stage"] = self.stage.value
        return payload

    @classmethod
    def from_dict(cls, payload: dict):
        return cls(
            node_id=payload["node_id"],
            parent_id=payload["parent_id"],
            stage=ExperimentStage(payload["stage"]),
            status=payload["status"],
            plan=payload["plan"],
            metrics=payload["metrics"],
            artifacts=payload["artifacts"],
            verification_passed=payload["verification_passed"],
        )