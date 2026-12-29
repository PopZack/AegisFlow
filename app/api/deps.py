"""接口依赖：Bearer 令牌校验（Settings.app_token 为空时关闭认证；SSE 允许 ?token=）。"""

from fastapi import Depends, HTTPException, Request

from app.core.config import settings


def require_token(request: Request, token: str = "") -> None:
    """校验 Authorization: Bearer <token> 或查询参数 token；未配置 app_token 时直接放行。"""
    if not settings.app_token:
        return
    header = request.headers.get("Authorization", "")
    presented = header.removeprefix("Bearer ").strip() if header.startswith("Bearer ") else token
    if presented != settings.app_token:
        raise HTTPException(status_code=401, detail="无效或缺失令牌")


auth_required = Depends(require_token)
