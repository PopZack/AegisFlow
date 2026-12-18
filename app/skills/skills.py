"""场景 Skill：按任务匹配的领域提示词包。"""

from dataclasses import dataclass


@dataclass
class Skill:
    name: str
    description: str
    keywords: list[str]
    prompt: str


SKILLS: list[Skill] = [
    Skill(
        name="windows_performance",
        description="Windows 性能排查",
        keywords=["卡", "慢", "卡顿", "性能", "cpu", "内存", "memory", "performance", "slow"],
        prompt="排查 Windows 性能问题的建议路径：1) 先看整体指标（CPU/内存）；"
               "2) 内存高时按内存排序列出进程找大户；3) CPU 高时按 CPU 排序；"
               "4) 检查磁盘剩余空间；5) 关注 MemCompression（内存压缩活跃说明内存紧张）。",
    ),
    Skill(
        name="python_environment",
        description="Python 环境诊断",
        keywords=["python", "依赖", "虚拟环境", "pip", "venv", "import"],
        prompt="诊断 Python 环境问题的建议：1) 先查 Python 版本和解释器路径（是否在虚拟环境中）；"
               "2) 检查系统整体状态排除资源问题；"
               "3) 列出进程看是否有多个 python.exe 实例冲突。",
    ),
    Skill(
        name="docker_troubleshooting",
        description="Docker 排查",
        keywords=["docker", "容器", "container", "镜像", "image"],
        prompt="排查 Docker 问题的建议：1) 检查系统资源（CPU/内存/磁盘——Docker 对资源敏感）；"
               "2) 列出进程找 docker/com.docker 相关进程是否在运行；"
               "3) 检查监听端口（2375/2376 Docker API、容器映射端口）。",
    ),
]


def match_skill(request: str) -> Skill | None:
    """按任务文本匹配 Skill：关键词任一命中返回第一个。"""
    text = request.lower()
    for skill in SKILLS:
        if any(kw in text for kw in skill.keywords):
            return skill
    return None
