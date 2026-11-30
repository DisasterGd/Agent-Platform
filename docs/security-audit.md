# 安全审计报告（v0.9.6 → v1.0 发布前）

- 审计日期：2026-11-30
- 范围：backend 全部路由与服务、Agent 工具层、前端渲染链（Markdown/SSE/上传预览）、Docker/Caddy 部署配置
- 方法：白盒代码审计（两个独立审计通道 + 全部 critical/high 发现人工逐行复核）；每条结论以 `文件:行号` 为准，区分「已证实」与「部署期需核查」

---

## 一、发现清单

### 🔴 CRITICAL

**1. 同源存储型 XSS：上传/下载链路允许 HTML/SVG inline 直出**

- 位置：`backend/apps/api/routes/files.py:31-40`（上传仅查 20MB，无类型白名单）、`files.py:49-73`（`?inline=true` 时 `media_type=content_type_for(display)` 且 `content_disposition_type="inline"`）、`infrastructure/filetypes.py`（`.html`→`text/html`、`.svg`→`image/svg+xml`）、`routes/library.py` PATCH（`display` 显示名可被重命名改后缀）
- 已证实链路：攻击者上传 `.html`（内含脚本）→ 任何来源（提示注入：web_search/fetch_url 外部内容诱导模型 `write_file` 产出恶意 HTML 亦可）→ 模型在回复中输出相对链接 `[预览](/api/files/uploads/u1/x.html?inline=true)`（react-markdown 对无协议相对链接原样放行）→ 受害者点击 → 脚本以同源身份执行，可携带 cookie 调全部 `/api/*`；cloud 模式下可跨用户投递（会话接管）
- 修复（三件套）：
  1. **inline 白名单**：`download_file` 只对安全类型放行 inline（`image/*` 除 svg、`audio/*`、`video/*`、`text/plain`、`application/pdf`），其余一律 `attachment`；
  2. **MIME 以落盘真名 `stored_name` 为准**而非可重命名的 display 名（display 只影响下载文件名）；
  3. 全站加 `X-Content-Type-Options: nosniff` + CSP（见 #4，部署层一次解决）。

### 🟠 HIGH

**2. `fetch_url` 工具 SSRF（无内网/元数据地址防护）**

- 位置：`backend/src/agent_platform/tools/builtin/fetch.py:91-94`——`httpx.AsyncClient(follow_redirects=True)` 裸 GET 任意 URL；`127.0.0.1`、`10.x`、`192.168.x`、`169.254.169.254`（云厂商元数据端点）全部可达；URL 来自模型，而模型上下文可被 web_search 结果注入（`fetch.py:14-18` 自己写明"取自搜索结果"）
- 场景：云端部署时，注入指令让工具抓取 metadata 端点/内网服务，正文回填模型上下文外泄
- 修复：解析 host → `ipaddress` 判 `is_loopback/is_private/is_link_local/is_reserved` 拒绝；scheme 仅 http/https；重定向后对最终 URL 再校验一次（或直接 `follow_redirects=False` + 手动逐跳校验）；DNS 解析后的 IP 也要再查（防 rebinding 的第一层）

**3. `/settings/discover-models` 借服务器出网探测**

- 位置：`backend/apps/api/routes/settings.py:76-100` + `infrastructure/model_discovery.py`——接受任意 `base_url`（仅 http(s) 前缀），GET `{base_url}/models`，异常时把**远端响应原文片段**（`_error_brief`，200 字）作为 400 detail 回显给用户
- 场景：cloud 已登录用户填 `http://10.0.0.5:8080` 探测内网服务并读回响应
- 修复：BYOK 自定义 base_url 是产品需求不能一刀切——cloud 模式下禁私网 host 与 `http://`（HTTPS-only）；`_error_brief` 脱敏为状态码+固定文案，不回显响应体；local 模式可保留宽松（单机自用）

### 🟡 MEDIUM

**4. 全站无安全响应头**（`deploy/Caddyfile` 全文仅 reverse_proxy）——缺 `X-Content-Type-Options: nosniff`（放大 #1）、CSP、`X-Frame-Options/frame-ancestors`（点击劫持）、Referrer-Policy。修复：Caddy 统一注入 `header` 块。

**5. 限流按 `request.client.host` 计数，但容器未启用 `--proxy-headers`**（`apps/api/main.py:116` 限流 + `services/auth_service.py:36` 发码频控；`Dockerfile:31` CMD 无 `--proxy-headers`；代码无 X-Forwarded-For 解析）——compose 下所有用户共享 Caddy IP：①单人刷满即全平台 429；②每 IP 20 码/天 = **全平台每天 20 个验证码**，登录被单点打挂。修复：Dockerfile CMD 加 `--proxy-headers --forwarded-allow-ips=*`（仅容器内网可信）。

**6. `/api/health/database` 匿名可访问且回显原始 DB 异常**（`routes/health.py:18-23`）——泄露 DB 主机/账号（"Access denied for user 'agent_user'@..."）。修复：响应只回 `{"status":"ok|degraded"}`，异常细节只进日志。

**7. 模型调用异常原文推给前端**（`services/chat_service.py:514-516` `yield error(f"模型调用失败：{exc}")`）——openai/httpx 异常含 base_url/主机名。修复：统一转固定文案 + 异常细节进日志。

**8. 上传整读内存**（`files.py:31-33` 先 `await file.read()` 再判 20MB）——已登录用户可一次传任意大文件撑爆内存。修复：按 `file.size`（浏览器提供的头，可伪造就再分块读）或分块读累计超限即断。

**9. `MAIL_PROVIDER=console` 为默认值**（`config.py:66`）——cloud 漏配 SMTP 时验证码明文进容器日志。修复：cloud 模式启动时若 MAIL_PROVIDER=console 打印显著警告（或拒绝启动 SMTP 前置检查）；部署文档置顶强调。

### ⚪ LOW（记录在案，按性价比决定是否修）

| # | 位置 | 问题 | 建议 |
|---|---|---|---|
| 10 | `repositories/local_projects.py:37` | `allow_write` 默认 True：注入链可改写本机真实文件（`local_fs.py` 已限 root 内/2MB） | 默认改 False，UI 开启 |
| 11 | `routes/admin.py:207-208` | 测试邮件 502 回显 SMTP 握手细节（管理员已可信） | detail 固定文案 |
| 12 | `docker-compose.yml:49` | `SITE_ADDRESS` 缺省 `:80` 明文跑 cookie | 注释已有；改 compose 强校验域名 |
| 13 | `docker-compose.yml:36` | MySQL healthcheck 把 root 口令拼进命令行（docker inspect 可见） | 改用 `--password=$MYSQL_ROOT_PASSWORD` 环境引用或接受（容器内网） |
| 14 | `Dockerfile:14-31` | 容器 root 运行、无 `USER` | 加非 root 用户 + 文件属主调整 |
| 15 | `frontend/index.html:11-16` | 生产页外链 fonts.googleapis.com（泄露访客 IP/国内可能阻断） | 自托管字体或 `font-display:swap` + 预连接移除 |
| 16 | `repositories/auth.py:30-37` | 会话 30 天纯滑动、无绝对上限 | 加 90 天绝对过期 |
| 17 | `services/auth_service.py` 等多处 | naive `datetime.now()` 做 TTL 窗口 | 进程内自洽，记录即可 |

## 二、已经做对的（保持，勿重复加码）

1. **鉴权覆盖完整**：15 个路由文件逐个核查，全部变更端点过 `Depends(get_current_user_id)`，admin 全端点过 `require_admin`；服务层二次校验 `user_id` 归属
2. **路径安全扎实**：`storage/local.py:129-130` 拒绝穿越/绝对路径；本地项目 `safe_resolve`（resolve 展开符号链接 + `is_relative_to` 判界）；`write_file`/`create_zip` 取 basename + 后缀白名单 + zip 内路径拒 `..`；**全库无解压外部 zip 的代码**
3. **密钥纪律**：HTTP 只回 `has_api_key`；Key 全走 Authorization 头（不进 URL）；cloud 缺 SERVICE_SECRET 拒绝加密；`.env` 兜底仅 local
4. **认证机制**：token `secrets.token_urlsafe(32)` + 库存 SHA-256；验证码 6 位 + 10min + 5 次尝试 + 频控（1/分、5/时、10/天）+ 不区分邮箱存在性；cookie HttpOnly + SameSite=Lax + cloud 加 Secure；CSRF 面极小
5. **SQL 全参数化**（LIKE 有转义），知识库索引判据用 `category=="uploads"`
6. **前端渲染链**：react-markdown 9（无 rehype-raw，raw HTML 全转义；href 协议白名单）；KaTeX 未开 trust；mermaid `securityLevel:"strict"`；5 处 `target="_blank"` 全带 noreferrer；localStorage 无任何 token/Key
7. **部署面**：MySQL 不映射端口、公网仅 Caddy 80/443、MYSQL 口令强制注入、caddy admin 仅容器内
8. **compose 内网隔离**：app 不 expose、生图代取限 https≤10MB

## 三、v1.0 安全加固路线（建议）

**P0（发布阻塞，约 1-2 天工作量）**：✅ **已全部落地（v0.9.8，2026-11-30）**——
- ✅ #1 inline 白名单（`filetypes.inline_safe_media_type`）+ stored_name MIME + nosniff（`apps/api/main.py` 全站中间件）
- ✅ #2 fetch_url 私网防护（`infrastructure/netguard.py` + 逐跳校验）
- ✅ #3 discover-models cloud HTTPS-only + `_error_brief` 脱敏
- ✅ #4 Caddy 安全头块（nosniff + frame-ancestors 'none' + Referrer-Policy + 首轮宽松 CSP）
- ✅ #5 `--proxy-headers`（一行 Dockerfile 改动，救活全部限流）
- 验收测试：`tests/test_netguard.py`（8 例）+ filetypes 白名单断言 + `_error_brief` 回归，全量 189 passed；**部署态验收 ✅（2026-11-30 compose 演练实测）**：
  - CSP：浏览器实测零违规——首验发现 `font-src` 漏放 `data:`（前端内联 woff2 被拦），已修 Caddyfile（font-src 加 data:）并热重载复验通过；mermaid/KaTeX 的真实渲染待用户在云端账号配置 API Key 后自测一条消息（静态资产加载已零违规）
  - XFF/限流：`/proc/1/cmdline` 确认 `--proxy-headers --forwarded-allow-ips=*` 生效；uvicorn 访问日志 client=172.18.0.1（宿主经 XFF 传入，端口填 0 为处理标志）≠ caddy 容器 IP 172.18.0.4 → XFF 被采用、旧"全平台共享 caddy 桶"已修；伪造 `X-Forwarded-For: 8.8.4.4` 被从右往左可信链校验正确忽略（防伪造语义 ✓）；限流阈值精确 120/min、60s 滑窗恢复 ✓。多公网用户分桶机制由此证明（单机 NAT 抹平源差异，无法直接演示两桶，标注为推理结论）

**P1（v1.0 内完成）**：#6 #7 #8 #9 + #14 + #12
**P2（记录/择机）**：#10 #11 #13 #15 #16 #17

**验收方法**：上传 `.html` 后请求 `?inline=true` 应得 `Content-Disposition: attachment`；`fetch_url` 传 `http://127.0.0.1:8000` 应被工具层拒绝并返回可读错误；`GET /api/health/database` 失败时不含 "Access denied"；容器内 `curl -H "X-Forwarded-For: 1.2.3.4" .../验证码` 连发 21 次第 21 次应对该伪造 IP 429 而非全平台共享计数。
