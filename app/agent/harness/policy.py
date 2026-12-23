"""工具治理策略：风险分级、审批要求与超时默认值。"""

from dataclasses import dataclass
from typing import Any

R0 = "R0"  # 只读观察，免审批
R1 = "R1"  # 低风险写，可逆，记录不审批
R2 = "R2"  # 高风险写/不可逆，必须审批


@dataclass(frozen=True)
class RiskPolicy:
    level: str
    needs_approval: bool
    timeout_seconds: int


POLICIES: dict[str, RiskPolicy] = {
    R0: RiskPolicy(R0, needs_approval=False, timeout_seconds=10),
    R1: RiskPolicy(R1, needs_approval=False, timeout_seconds=20),
    R2: RiskPolicy(R2, needs_approval=True, timeout_seconds=30),
}


def resolve_policy(tool: Any) -> RiskPolicy:
    """low/high 旧声明 → 三级策略，缺字段按只读处理。"""
    if getattr(tool, "risk_level", "low") == "high":
        return POLICIES[R2]
    if getattr(tool, "is_read_only", True):
        return POLICIES[R0]
    return POLICIES[R1]