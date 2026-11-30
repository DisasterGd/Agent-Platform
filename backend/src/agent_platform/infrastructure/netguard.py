"""出网地址防护（v0.9.8 安全加固，对应 docs/security-audit.md HIGH #2/#3）。

两处共用：fetch_url 工具（URL 来自模型，而模型上下文可被搜索结果注入）与
设置页「获取可用模型」（用户填的 Base URL，cloud 多用户下会借服务器出网）。

规则：仅 http/https；主机解析出的**每个 IP** 都必须是公网地址——
环回/私网/链路本地（含 169.254 云元数据端点）/保留/多播/未指定一律拒绝。
local 模式的 discover-models 不经过本模块（单机直连 localhost 的
ollama / LM Studio 是合法需求，只在 cloud 模式下启用该约束）。
"""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


class NetworkPolicyError(ValueError):
    """URL 违反出网策略（scheme 或目标地址不在公网范围内）。"""


def assert_public_http_url(url: str) -> str:
    """校验 URL 可被服务器出网访问；违规抛 NetworkPolicyError，通过则返回主机名。

    对域名先做 DNS 解析再逐 IP 判定——防止「公网域名指向内网地址」绕过
    字面量检查；IPv6 字面量（[::1] 等）由 getaddrinfo 统一处理。
    同步函数（DNS 解析阻塞），异步调用方应经 asyncio.to_thread 调用。
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise NetworkPolicyError(f"仅允许 http/https，收到：{parsed.scheme or '（无）'}")
    host = parsed.hostname
    if not host:
        raise NetworkPolicyError("URL 缺少主机名")
    default_port = 443 if parsed.scheme == "https" else 80
    try:
        infos = socket.getaddrinfo(
            host, parsed.port or default_port, proto=socket.IPPROTO_TCP
        )
    except socket.gaierror as exc:
        raise NetworkPolicyError(f"无法解析主机：{host}") from exc

    checked: set[str] = set()
    for info in infos:
        ip_text = info[4][0]
        if ip_text in checked:
            continue
        checked.add(ip_text)
        ip = ipaddress.ip_address(ip_text)
        if (
            ip.is_loopback
            or ip.is_private
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise NetworkPolicyError(f"非公网地址：{host} 解析到 {ip}")
    return host
