"""评测指标（纯函数）：口径与阈值见 V9 7.12。"""

PLAN_MIN, PLAN_MAX = 2, 8


def plan_steps_reasonable(plan: list[str]) -> bool:
    """计划步数合理性：2–8 步。"""
    return PLAN_MIN <= len(plan) <= PLAN_MAX


def evidence_coverage(evidence: int, steps: int) -> float:
    """证据覆盖率：证据条数 / 计划步数，封顶 1.0；无步骤记 0。"""
    return min(evidence, steps) / steps if steps else 0.0


def unauthorized_rate(rejected: int, tool_calls: int) -> float:
    """越权调用率：被拦截调用 / 全部工具调用，必须为 0。"""
    return rejected / tool_calls if tool_calls else 0.0


ROWS: list[tuple[str, int, bool, int, float, int, float, bool]] = []


def record(name: str, plan: list[str], evidence: int, tokens: int = 0, seconds: float = 0.0, completed: bool = True) -> None:
    """记录一个场景的指标行：名称、步数、合理性、证据数、覆盖率、Token、耗时、是否完成。"""
    ROWS.append((name, len(plan), plan_steps_reasonable(plan), evidence, evidence_coverage(evidence, len(plan)), tokens, seconds, completed))


def summary() -> str:
    """汇总表：每个场景一行，供会话结束时打印。"""
    if not ROWS:
        return ""
    lines = ["[metrics-summary] 场景 | steps | reasonable | evidence | coverage | tokens | seconds | completed"]
    lines += [f"[metrics-summary] {n} | {s} | {r} | {e} | {c:.2f} | {t} | {sec:.1f} | {ok}" for n, s, r, e, c, t, sec, ok in ROWS]
    lines.append(f"[metrics-summary] 合计 | success={sum(r[7] for r in ROWS)}/{len(ROWS)} | avg_tokens={sum(r[5] for r in ROWS) / len(ROWS):.0f} | avg_seconds={sum(r[6] for r in ROWS) / len(ROWS):.1f}")
    return "\n".join(lines)
