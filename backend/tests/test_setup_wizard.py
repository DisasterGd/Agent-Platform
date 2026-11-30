"""setup_wizard 纯函数测试（GUI 流程用 `python run.py --setup` 手动验证，不入自动化）。"""
from __future__ import annotations

import re

from setup_wizard import (
    build_database_url,
    extract_prefill,
    generate_password,
    mask_url,
    substitute_env,
)


def test_generate_password_url_safe() -> None:
    for _ in range(50):
        pw = generate_password()
        assert 20 <= len(pw) <= 32
        # URL 安全字符集 → 拼进 DATABASE_URL 无需编码
        assert re.fullmatch(r"[A-Za-z0-9_-]+", pw)


def test_build_database_url() -> None:
    url = build_database_url("abc_-123")
    assert url == (
        "mysql+pymysql://proteus_user:abc_-123@127.0.0.1:3306/agent_platform?charset=utf8mb4"
    )


def test_mask_url_hides_password() -> None:
    masked = mask_url(build_database_url("secret_pw"))
    assert "secret_pw" not in masked
    assert "proteus_user:***@127.0.0.1:3306/agent_platform" in masked


def test_substitute_env_replaces_only_targets() -> None:
    template = (
        "APP_NAME=Proteus\n"
        "DATABASE_URL=mysql+pymysql://agent_user:password@127.0.0.1:3306/agent_platform?charset=utf8mb4\n"
        "LLM_API_KEY=\n"
        "SEARCH_PROVIDER=auto\n"
    )
    out = substitute_env(template, build_database_url("real_pw"), "sk-test")
    assert "DATABASE_URL=mysql+pymysql://proteus_user:real_pw@" in out
    assert "LLM_API_KEY=sk-test" in out
    assert "APP_NAME=Proteus" in out
    assert "SEARCH_PROVIDER=auto" in out
    assert "agent_user:password" not in out


def test_extract_prefill() -> None:
    env = (
        "DATABASE_URL=mysql+pymysql://u:p@127.0.0.1:3306/db?charset=utf8mb4\n"
        "LLM_API_KEY=sk-abc\n"
        "APP_NAME=Proteus\n"
    )
    pre = extract_prefill(env)
    assert pre["DATABASE_URL"].startswith("mysql+pymysql://")
    assert pre["LLM_API_KEY"] == "sk-abc"
    assert "APP_NAME" not in pre  # 只关心向导管理的两项


def test_extract_prefill_empty_values_skipped() -> None:
    pre = extract_prefill("DATABASE_URL=\nLLM_API_KEY=  \n")
    assert pre == {}
