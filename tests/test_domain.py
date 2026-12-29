"""领域层纯单测：不建库，验证结论策略。"""

from app.domain.incident import ConclusionPolicy, EvidenceItem, Incident


def test_conclusion_rejected_without_evidence():
    incident = Incident(request="磁盘占用")
    assert not ConclusionPolicy.can_conclude(incident)
    assert ConclusionPolicy.validate("系统正常", incident) == "证据不足，不得下结论"


def test_conclusion_must_cite_evidence_id():
    incident = Incident(request="磁盘占用")
    incident.add_evidence(EvidenceItem("[E1]", "get_disk_usage", "70%", ""))
    assert ConclusionPolicy.validate("系统正常", incident) == "结论必须引用至少一个证据 ID"
    assert ConclusionPolicy.validate("依据 [E1] 系统正常", incident) is None
