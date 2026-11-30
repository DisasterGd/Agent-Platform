# Proteus

本地优先的智能 Agent 平台：单机免登录即用，也可切换为多用户云端服务。React + TypeScript + Vite 前端，
FastAPI + MySQL（SQLAlchemy 2.x + Alembic）后端，SSE 流式输出；默认接入 DeepSeek（OpenAI 兼容接口），
可自由组合任意兼容厂商。当前版本 **v1.0.0**，逐版本更迭见 [docs/version-history.md](docs/version-history.md)。
产品名 **Proteus**（v0.9.3 定名）；仓库 Agent-Platform 与包名 agent-platform 等代码层名称不变。

## 功能一览

- **对话**：SSE 流式输出；Markdown / LaTeX 公式 / Mermaid 流程图 / 代码高亮复制；重新生成按版本链保留，气泡上 `‹ n/N ›` 翻页回看
- **工具调用**：Agent 自动决定调用 `web_search` / `fetch_url` / `generate_file` / `write_file` / `create_zip` / `generate_image` / `search_knowledge`，最多 6 轮
- **任务规划与执行**：Planner 生成 ≤6 步计划 → 人工审阅编辑 → Runner 逐步执行；程序化校验产出——模型声称完成 ≠ 真的完成
- **三级记忆**：全局 / 项目 / 会话（超长自动压缩），对话后自动提炼归类，设置页可视化管理
- **知识库**：上传文档自动切块索引，关键词 + 向量 hybrid 检索（嵌入角色可选，未配置静默降级纯关键词）
- **资料库**：上传与 AI 生成的文件统一管理——类型页签、项目分组、预览、重命名、下载
- **多模型角色化**：reasoning / vision / image_gen / embedding 四角色各配各的厂商与 Key，凭据加密落盘、HTTP 层永不回显
- **本地项目（伪编辑器）**：注册真实目录，Agent 可浏览与读写真实文件（路径安全层防越界，默认只读）
- **账号体系**：`AUTH_MODE=local|cloud` 双模式——本地免登录；云端邮箱验证码登录、按用户隔离数据、admin 三件套
- **桌面体验**：双击 `start.bat` 或便携 exe 即用，浏览器就是界面

## 快速开始

| 组件 | 版本 |
| --- | --- |
| Windows | 10/11 |
| Python | **3.11 及以上（开发环境为 3.12）** |
| Node.js | 20.19+ 或 22.12+（仅开发/自打包需要） |
| MySQL | 8.x |
| Git | 任意 |

### 方式一：便携 exe（最简）

双击 `dist\Proteus.exe`：首次运行弹出**图形配置向导**（自动检测 MySQL、一键建库、模型 Key 可跳过），点「启动」即用；或用安装包 `Proteus-Setup-<版本>.exe`（附开始菜单/桌面快捷方式与卸载器）。自行打包步骤见
[docs/release-guide.md](docs/release-guide.md)。

### 方式二：双击启动器

双击仓库根目录的 **`start.bat`**：自动检查虚拟环境 / 前端构建 → 跑数据库迁移（幂等）→ 启动后端 →
打开浏览器。首次使用会自动弹出**图形配置向导**（与便携 exe 相同，填一次 root 密码即自动建库）；开发者想手动准备环境可参照下方"手动搭建"。之后每次双击即可。
黑色控制台窗口就是启动器本体，关闭即停止服务；`make_shortcut.bat` 可在桌面生成快捷方式。

### 方式三：手动搭建（开发者）

```powershell
# 1. 建库（MySQL 客户端执行一次，替换密码）
#    CREATE DATABASE agent_platform CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
#    CREATE USER 'agent_user'@'localhost' IDENTIFIED BY '请替换为强密码';
#    GRANT ALL PRIVILEGES ON agent_platform.* TO 'agent_user'@'localhost'; FLUSH PRIVILEGES;

# 2. 虚拟环境与依赖（仓库根目录）
py -3.12 -m venv .venv
cd backend
..\.venv\Scripts\python.exe -m pip install -e ".[dev]"

# 3. 环境变量（仓库根目录，编辑见下节）
Copy-Item .env.example .env

# 4. 迁移 + 初始化 + 启动（backend 目录下）
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe ..\scripts\init_db.py
..\.venv\Scripts\python.exe run.py    # 托管前端 dist 并打开浏览器
```

前端开发模式另开终端：`cd frontend && npm install && npm run dev`（:5173，`/api` 代理到 :8000）；
生产形态 `npm run build` 产出 `dist/`，之后只需启动后端。

验证：访问 <http://127.0.0.1:8000/api/health/database> 应返回 `{"status":"ok","database":"connected"}`；
完整 12 条验收清单见 [docs/version-history.md 附录](docs/version-history.md#附录安装后验收清单)。

## 配置

`.env` 只放**启动级**配置（一般由首启向导自动写出，无需手编；已 gitignore，勿提交）：

| 变量 | 说明 |
| --- | --- |
| `DATABASE_URL` | MySQL 连接串（密码含 `@ : / #` 等字符需 URL 编码） |
| `LLM_API_KEY` | DeepSeek API Key；**不填也能跑**（回退本地演示回复；云端模式为 BYOK，不兜底） |
| `AUTH_MODE` | `local`（默认，免登录）/ `cloud`（验证码登录多用户） |
| `SERVICE_SECRET` / `ADMIN_EMAIL` | 仅 cloud 模式：加密密钥派生与首个管理员邮箱 |
| `SEARCH_PROVIDER` | 联网搜索源：`auto` 默认（DuckDuckGo→Bing 抓取回退，零配置）；`bing` / `tavily` 需 `SEARCH_API_KEY` |

模型、邮件通道、搜索源等**业务配置都在界面里改**（「设置 → 模型 / 平台」），存库即时生效、优先级高于 `.env`。

## 云端部署

Docker 三件套（caddy 对外 + app + mysql）+ Cloudflare Tunnel 零成本上线路线：

1. `.env` 设 `AUTH_MODE=cloud`、`SERVICE_SECRET`、`ADMIN_EMAIL`、`MYSQL_PASSWORD` / `MYSQL_ROOT_PASSWORD`；
2. 仓库根目录 `docker compose up -d --build`（app 启动自动跑迁移）；
3. 本地演练 `http://localhost`；上线装 cloudflared 建 Tunnel 指向 `http://localhost:80`。

手把手教程（装 Docker → 彩排 → Tunnel 两条路线 → 运维清单）见
[docs/deploy-guide.md](docs/deploy-guide.md)；压测脚本 `deploy/locustfile.py`。

## 目录结构

```text
backend/
  apps/api/                  FastAPI 路由（chat / tasks / files / library / knowledge / settings / auth / admin / health …）
  src/agent_platform/        核心库
    core/                    agent 工具循环 · planner/runner 任务规划执行 · context 上下文 · events SSE 事件词汇表
    memory/                  三级记忆（压缩 / 提炼 / 注入）
    knowledge/               知识库切块 / 摄取 / 检索
    models/                  大模型适配层（供应商登记表）
    tools/                   工具注册表 + 内置工具
    services/                业务用例层（chat / task / memory / knowledge / settings / library …）
    repositories/            数据访问层（唯一 DB 入口）
    infrastructure/          database / storage / search / generation / filetypes 类型词典 / secret_store Key 加密
  migrations/                Alembic 迁移（0001–0014）
frontend/
  src/components/            Sidebar / SearchModal / ProjectsModal / LibraryModal / TaskWorkspace / Markdown 富渲染 / SettingsModal …
  src/services/ · types/     API 封装（SSE）与类型定义
scripts/                     init_db / check_db / build_exe
deploy/                      Caddyfile · locustfile 压测
docs/                        架构 / API / 数据库 / 部署 / 发布 / 设计方案 / 版本更迭史
```

## 文档

| 文档 | 内容 |
| --- | --- |
| [docs/architecture.md](docs/architecture.md) | 分层数据流与架构约束 |
| [docs/api.md](docs/api.md) | HTTP / SSE 接口清单 |
| [docs/database.md](docs/database.md) | 表结构与迁移说明 |
| [docs/deploy-guide.md](docs/deploy-guide.md) | 手把手云端部署（Docker + Cloudflare Tunnel + 运维清单） |
| [docs/release-guide.md](docs/release-guide.md) | exe 打包与 GitHub 发布 |
| [docs/design-v0.7-v0.8.md](docs/design-v0.7-v0.8.md) | 账号体系与云端部署设计方案 |
| [docs/design-local-projects.md](docs/design-local-projects.md) | 本地项目（伪编辑器）设计方案 |
| [docs/version-history.md](docs/version-history.md) | 逐版本更迭史 + 安装验收清单 |

## 版本规划

| 版本 | 功能 | 主要目标 | 状态 |
| --- | --- | --- | --- |
| v0.1 | 基础聊天、流式输出 | 打通前后端与模型 | ✅ |
| v0.2 | 工具调用 | 让模型能够使用外部工具 | ✅ |
| v0.3 | 任务规划与执行 | 支持多步骤任务 | ✅ |
| v0.4 | 记忆系统 | 保存和检索长期记忆 | ✅ |
| v0.5 | 知识库 | 支持文档上传、切块和检索 | ✅（v0.6.1 收尾切块与检索） |
| v0.6 | 多模型管理 | 支持不同模型切换 | ✅（v0.6.2 向量检索 + 生图实测） |
| v0.7 | 账号体系 | 注册、登录、权限管理 | ✅（v0.7.0 双模式 + 验证码登录 + 隔离 + 管理员） |
| v0.8 | 云端部署 | 多用户在线服务 | ✅ 0.8.x 交付物完成；compose 三件套演练 ✅（2026-11-30），公网暴露走 cloudflared Tunnel 随用随起 |
| v0.9 | 桌面启动器 | Windows 双击启动与云端连接 | ✅ v0.9.0 双击启动 + 便携 exe |
| v1.0 | 完整 Agent 平台 | 安全、稳定、可扩展 | ✅ **v1.0.0 正式发布（2026-11-30）**：安全加固 + 发行四件套 + UI 改造 + 演练验收 |

版本只是开发里程碑，不意味着每个版本必须严格按编号发布；逐版本细节见
[docs/version-history.md](docs/version-history.md)。

## 开源协议

本项目基于 [MIT License](LICENSE) 开源（Copyright © 2026 Disastergod）。
