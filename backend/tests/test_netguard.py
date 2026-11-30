"""v0.9.8 出网防护测试（docs/security-audit.md HIGH #2/#3 的验收）。

getaddrinfo 统一 monkeypatch，离线确定性；覆盖 fetch_url 与 discover-models
共用的 assert_public_http_url。
"""
from __future__ import annotations

import socket

import pytest

from agent_platform.infrastructure.netguard import (
    NetworkPolicyError,
    assert_public_http_url,
)


def _fake_dns(mapping: dict[str, list[str]]):
    """按主机名返回假 DNS 结果的 getaddrinfo 替身（IPv4，任意端口）；未登记 = NXDOMAIN。"""

    def fake(host: str, port: int, **_kw):
        ips = mapping.get(host)
        if ips is None:
            raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in ips]

    return fake


@pytest.fixture()
def dns(monkeypatch: pytest.MonkeyPatch):
    """默认 DNS 表：两个可解析的公网域名（测试专用 IP），未登记主机一律 NXDOMAIN。"""
    table = {"api.deepseek.com": ["104.18.7.123"], "example.org": ["93.184.216.34"]}
    fake = _fake_dns(table)
    monkeypatch.setattr(socket, "getaddrinfo", fake)
    return table


def test_accepts_public_domain_and_returns_host(dns) -> None:
    assert assert_public_http_url("https://api.deepseek.com/models") == "api.deepseek.com"
    assert assert_public_http_url("http://example.org/a?b=1") == "example.org"


def test_rejects_non_http_schemes() -> None:
    for url in ("file:///etc/passwd", "ftp://example.org/x", "gopher://x", "javascript://x"):
        with pytest.raises(NetworkPolicyError):
            assert_public_http_url(url)


def test_rejects_loopback_private_linklocal_literals() -> None:
    # 字面量 IP 不经 DNS 也必须被拦（含云元数据端点 169.254.169.254）
    for url in (
        "http://127.0.0.1:8000/api/health",
        "http://localhost/",
        "http://10.1.2.3/",
        "http://192.168.1.1/",
        "http://172.16.0.9/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://0.0.0.0/",
    ):
        with pytest.raises(NetworkPolicyError):
            assert_public_http_url(url)


def test_rejects_public_domain_resolving_into_private_network(dns) -> None:
    """绕过手法：公网域名把 A 记录指向内网——解析后的每个 IP 都要过检。"""
    dns["evil.example.com"] = ["10.0.0.5"]
    with pytest.raises(NetworkPolicyError, match="10\\.0\\.0\\.5"):
        assert_public_http_url("http://evil.example.com/")


def test_rejects_unresolvable_host(dns) -> None:
    with pytest.raises(NetworkPolicyError, match="无法解析"):
        assert_public_http_url("http://no-such-host-zzz.example/")


def test_rejects_empty_host() -> None:
    with pytest.raises(NetworkPolicyError):
        assert_public_http_url("http://")
