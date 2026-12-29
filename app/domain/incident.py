"""领域层：调查领域纯对象与规则（不依赖数据库/框架）。"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class EvidenceItem:
    """证据：来源工具 + 摘要 + 时间。"""
    evidence_id: str
    source: str
    summary: str
    observed_at: str


@dataclass
class Incident:
    """调查事件：现象、证据集合、结论。"""
    request: str
    evidence: list[EvidenceItem] = field(default_factory=list)
    conclusion: str = ""

    def add_evidence(self, item: EvidenceItem) -> None:
        self.evidence.append(item)


class ConclusionPolicy:
    """结论规则：证据不足不得下结论；结论必须引用证据 ID。"""

    @staticmethod
    def can_conclude(incident: Incident) -> bool:
        return len(incident.evidence) > 0

    @staticmethod
    def validate(conclusion: str, incident: Incident) -> str | None:
        """返回违规说明，合法返回 None。"""
        if not ConclusionPolicy.can_conclude(incident):
            return "证据不足，不得下结论"
        if incident.evidence and not any(e.evidence_id in conclusion for e in incident.evidence):
            return "结论必须引用至少一个证据 ID"
        return None
