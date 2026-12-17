from dataclasses import dataclass, field


@dataclass
class AgentState:
    messages: list[dict] = field(default_factory=list)
    step: int = 0
    total_tokens: int = 0
