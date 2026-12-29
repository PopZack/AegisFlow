from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    llm_api_key: str = ""
    llm_base_url: str = "https://open.bigmodel.cn/api/paas/v4/"
    llm_model: str = "glm-5.3"
    llm_model_light: str = "deepseek-v4.1-flash"
    llm_price_per_1k: float = 0.002
    llm_price_light_per_1k: float = 0.0005
    report_max_chars: int = 6000
    tool_cache_ttl_seconds: int = 60
    agent_max_steps: int = 12
    agent_max_calls_per_step: int = 3
    agent_max_seconds: int = 300
    token_budget: int = 50000
    rag_weight_vector: float = 0.6
    rag_weight_keyword: float = 0.3
    rag_weight_title: float = 0.1
    rag_min_score: float = 0.35
    mcp_allowed_tools: list[str] = [
        "get_system_metrics",
        "list_processes",
        "get_disk_usage",
        "list_listening_ports",
        "inspect_python_env",
    ]
    database_url: str = "sqlite:///aegisflow.db"
    app_token: str = ""
    log_level: str = "INFO"

    model_config = {"env_file": ".env"}


settings = Settings()
