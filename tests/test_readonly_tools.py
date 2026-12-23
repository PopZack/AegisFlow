from app.tools.readonly import (
    get_disk_usage,
    get_system_metrics,
    inspect_python_env,
    list_listening_ports,
    list_processes,
)
from app.tools.registry import registry


def test_registry_lists_5_tools():
    tools = registry.list_openai_tools()
    names = {t["function"]["name"] for t in tools}
    assert {"get_system_metrics", "list_processes", "get_disk_usage", "list_listening_ports", "inspect_python_env"} <= names
    assert tools[0]["type"] == "function"


def test_get_system_metrics():
    result = get_system_metrics()
    assert "cpu_percent" in result


def test_list_processes():
    result = list_processes(limit=5)
    assert len(result) <= 5


def test_get_disk_usage():
    result = get_disk_usage("C:\\")
    assert result["total_gb"] > 0


def test_list_listening_ports():
    result = list_listening_ports()
    assert isinstance(result, list)


def test_inspect_python_env():
    result = inspect_python_env()
    assert result["python_version"]
