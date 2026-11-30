"""Proteus 首次运行图形配置向导（v0.9.5）。

设计目标：小白双击 exe 后只「点几下、填一两个框」就能完成配置：
    检测 MySQL（在运行 / 装了没启动 / 没装）→ 填一次 root 密码 → 自动建库建号
    → 模型 Key（可跳过）→ 写 .env（自动生成专用账号随机密码）→ 启动。

边界约束：
- 只依赖标准库 tkinter + pymysql，不 import apps/agent_platform（它运行在应用启动之前）；
- root 密码只在内存中用于建库，绝不落盘、不写日志；.env 里只写专用账号（随机密码）；
- 任何一步失败都给出可操作的中文提示与出口（重试 / 一键启动服务 / 高级连接串 / 跳过）。

由 run.py 调用：
    ensure_env_file(env_path, repo_root, force=False) -> Path | None
    .env 已存在且未 force 时直接返回；否则弹窗，完成后写出 .env 并返回路径，
    用户中途关窗且未写出配置时返回 None。
"""
from __future__ import annotations

import re
import secrets
import socket
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import ttk

import pymysql

INDIGO = "#1E2A5E"
OK_GREEN = "#1B7F3B"
ERR_RED = "#B3261E"
MUTED = "#6B7280"
YUI = "Microsoft YaHei UI"

DB_NAME = "agent_platform"
DB_USER = "proteus_user"
DB_HOST = "127.0.0.1"
DB_PORT = 3306

WINGET_CMD = "winget install Oracle.MySQL"
MYSQL_DOWNLOAD = "https://dev.mysql.com/downloads/installer/"
DEEPSEEK_CONSOLE = "https://platform.deepseek.com/"

# ---------- 纯函数（tests/test_setup_wizard.py 覆盖） ----------


def generate_password() -> str:
    """专用账号密码：URL 安全字符集（无需 URL 编码即可拼进 DATABASE_URL）。"""
    return secrets.token_urlsafe(18)


def build_database_url(
    password: str, host: str = DB_HOST, port: int = DB_PORT,
    name: str = DB_NAME, user: str = DB_USER,
) -> str:
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}?charset=utf8mb4"


def mask_url(url: str) -> str:
    """展示用：隐去密码段。"""
    return re.sub(r"(?<=//)([^:/@]+):[^@]+@", r"\1:***@", url)


def substitute_env(template: str, database_url: str, llm_key: str) -> str:
    text = re.sub(r"(?m)^DATABASE_URL=.*$", f"DATABASE_URL={database_url}", template)
    return re.sub(r"(?m)^LLM_API_KEY=.*$", f"LLM_API_KEY={llm_key}", text)


def extract_prefill(env_text: str) -> dict[str, str]:
    """--setup 重开向导时从现有 .env 提取可预填项。"""
    out: dict[str, str] = {}
    for key in ("DATABASE_URL", "LLM_API_KEY"):
        m = re.search(rf"(?m)^{key}=(.*)$", env_text)
        if m and m.group(1).strip():
            out[key] = m.group(1).strip()
    return out


# ---------- 环境探测与配置动作 ----------


def mysql_port_open(host: str = DB_HOST, port: int = DB_PORT) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.8)
        return s.connect_ex((host, port)) == 0


def find_mysql_service() -> str | None:
    """列出 Windows 服务里名字含 MySQL 的第一个（本机一般只有一个）。"""
    if sys.platform != "win32":
        return None
    try:
        out = subprocess.run(
            ["sc", "query", "state=", "all"],
            capture_output=True, text=True, timeout=8, check=False,
        ).stdout
    except Exception:  # noqa: BLE001 — 探测失败按“未装”处理
        return None
    for line in out.splitlines():
        if "SERVICE_NAME" in line:
            name = line.split()[-1].strip()
            if "mysql" in name.lower():
                return name
    return None


def start_mysql_service(name: str) -> None:
    """弹 UAC 以管理员启动服务；拒绝/失败静默（界面随后重测端口并给出手动指引）。"""
    if sys.platform != "win32":
        return
    import ctypes

    ctypes.windll.shell32.ShellExecuteW(None, "runas", "net", f"start {name}", None, 0)


def provision_database(root_password: str, host: str = DB_HOST, port: int = DB_PORT) -> str:
    """以 root 建库 + 专用账号，返回写进 .env 的 DATABASE_URL。

    同时创建 @'localhost' 与 @'127.0.0.1' 两个账号条目，规避
    skip_name_resolve 等服务端配置导致的账号匹配歧义。
    """
    conn = pymysql.connect(
        host=host, port=port, user="root", password=root_password,
        connect_timeout=5, charset="utf8mb4",
    )
    password = generate_password()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS {DB_NAME} "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            for h in ("localhost", "127.0.0.1"):
                cur.execute(
                    f"CREATE USER IF NOT EXISTS '{DB_USER}'@'{h}' IDENTIFIED BY %s",
                    (password,),
                )
                cur.execute(f"ALTER USER '{DB_USER}'@'{h}' IDENTIFIED BY %s", (password,))
                cur.execute(f"GRANT ALL PRIVILEGES ON {DB_NAME}.* TO '{DB_USER}'@'{h}'")
            cur.execute("FLUSH PRIVILEGES")
        conn.commit()
    finally:
        conn.close()
    return build_database_url(password, host, port)


def restrict_env_permissions(env: Path) -> None:
    """.env 含密钥，收紧权限（best-effort；与原 run.py 行为一致）。"""
    try:
        if sys.platform == "win32":
            import getpass

            subprocess.run(
                ["icacls", str(env), "/inheritance:r", "/grant:r",
                 f"{getpass.getuser()}:(F)", "*S-1-5-32-544:(F)", "*S-1-5-18:(F)"],
                check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        else:
            env.chmod(0o600)
    except Exception as exc:  # noqa: BLE001 — 权限收紧尽力而为
        print(f"（提示）收紧 .env 权限失败，已忽略：{exc}")


def write_env_file(
    env_path: Path, template_path: Path, database_url: str, llm_key: str,
) -> None:
    text = substitute_env(
        template_path.read_text(encoding="utf-8"), database_url, llm_key.strip(),
    )
    env_path.write_text(text, encoding="utf-8")
    restrict_env_permissions(env_path)


def friendly_db_error(exc: Exception) -> str:
    s = str(exc)
    if "Access denied" in s:
        return ("root 密码不正确。请核对安装 MySQL 时设置的密码后重试；"
                "若不确定，可用下方「已有数据库？」方式直接填连接串。")
    if "Can't connect" in s or "2003" in s or "ConnectionRefused" in s:
        return ("连不上 MySQL（127.0.0.1:3306）。请确认服务已启动；"
                "若装在其它端口，请用「已有数据库？」方式填完整连接串。")
    return f"连接失败：{s}"


# ---------- 向导界面 ----------


class _Wizard:
    """三步向导：① 数据库 ② 模型 Key（可选）③ 完成。线性前进，每屏只做一件事。"""

    def __init__(self, env_path: Path, repo_root: Path, prefill: dict[str, str]) -> None:
        self.env_path = env_path
        self.repo_root = repo_root
        self.prefill = prefill
        self.database_url: str | None = None
        self.db_source = ""  # 供完成页摘要
        self.result: Path | None = None

        self.root = tk.Tk()
        self.root.title("Proteus 首次配置")
        self.root.geometry("620x500")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        try:
            ico = Path(getattr(sys, "_MEIPASS", repo_root)) / "assets" / "brand" / "proteus.ico"
            if ico.exists():
                self.root.iconbitmap(str(ico))
        except Exception as exc:  # noqa: BLE001 — 窗口图标是装饰，失败不阻塞
            print(f"（提示）向导窗口图标加载失败，已忽略：{exc}")

        style = ttk.Style(self.root)
        for name, kw in {
            "TButton": {"font": (YUI, 10), "padding": (12, 6)},
            "Big.TButton": {"font": (YUI, 12, "bold"), "padding": (24, 10)},
            "TLabel": {"font": (YUI, 10)},
            "Title.TLabel": {"font": (YUI, 24, "bold"), "foreground": INDIGO},
            "Step.TLabel": {"font": (YUI, 13, "bold")},
            "Status.TLabel": {"font": (YUI, 10)},
            "Hint.TLabel": {"font": (YUI, 9), "foreground": MUTED},
        }.items():
            style.configure(name, **kw)

        self.container = ttk.Frame(self.root, padding=(28, 20))
        self.container.pack(fill="both", expand=True)
        self.frames: dict[str, ttk.Frame] = {}
        for name in ("welcome", "db", "model", "done"):
            frame = ttk.Frame(self.container)
            frame.grid(row=0, column=0, sticky="nsew")
            self.frames[name] = frame
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self._build_welcome()
        self._build_db()
        self._build_model()
        self._build_done()
        self.show("welcome")

    # ---- 框架切换 ----

    def show(self, name: str) -> None:
        frame = self.frames[name]
        if name == "db":
            self._refresh_db_status()
        frame.tkraise()

    def _step_header(self, frame: ttk.Frame, step: str, title: str) -> None:
        ttk.Label(frame, text=f"{step} · {title}", style="Step.TLabel").pack(anchor="w", pady=(0, 4))
        ttk.Label(frame, text="─" * 44, foreground="#D5D9E2").pack(anchor="w", pady=(0, 12))

    # ---- 第 0 屏：欢迎 ----

    def _build_welcome(self) -> None:
        f = self.frames["welcome"]
        ttk.Label(f, text="Proteus", style="Title.TLabel").pack(anchor="w", pady=(36, 2))
        ttk.Label(f, text="本地优先的 AI 工作台 · 首次使用配置向导", foreground=MUTED).pack(anchor="w")
        ttk.Label(
            f, text="只需三步，约 1 分钟：\n\n"
                    "    ① 连接数据库（自动建库，只要填一次 root 密码）\n"
                    "    ② 填模型 Key（可跳过，演示模式也能用）\n"
                    "    ③ 完成，自动启动\n\n"
                    "全程只在本机操作，数据不出你的电脑。",
            justify="left",
        ).pack(anchor="w", pady=(22, 8))
        big = ttk.Button(f, text="开始配置 →", style="Big.TButton", command=lambda: self.show("db"))
        big.pack(anchor="w", pady=(20, 0))
        ttk.Label(
            f, text="提示：需要本机已安装 MySQL（向导会自动检测并指引导装）。",
            style="Hint.TLabel",
        ).pack(anchor="w", pady=(18, 0))

    # ---- 第 1 屏：数据库 ----

    def _build_db(self) -> None:
        f = self.frames["db"]
        self._step_header(f, "第 1 步", "数据库 —— 存放对话、记忆与文件")
        self.db_status_area = ttk.Frame(f)
        self.db_status_area.pack(fill="x")
        self.db_action_area = ttk.Frame(f)
        self.db_action_area.pack(fill="x", pady=(6, 0))

        nxt = ttk.Frame(f)
        nxt.pack(fill="x", side="bottom", pady=(18, 0))
        self.db_next_btn = ttk.Button(
            nxt, text="下一步 →", style="Big.TButton", state="disabled",
            command=lambda: self.show("model"),
        )
        self.db_next_btn.pack(anchor="e")

    def _clear(self, frame: ttk.Frame) -> None:
        for child in frame.winfo_children():
            child.destroy()

    def _refresh_db_status(self) -> None:
        self._clear(self.db_status_area)
        self._clear(self.db_action_area)
        self.db_next_btn.configure(state="disabled")

        if mysql_port_open():
            ttk.Label(
                self.db_status_area, text="✓ 检测到 MySQL 正在本机运行（127.0.0.1:3306）",
                foreground=OK_GREEN,
            ).pack(anchor="w")
            ttk.Label(
                self.db_status_area,
                text="请输入安装 MySQL 时设置的 root 密码（只用于自动建库，不会被保存）：",
            ).pack(anchor="w", pady=(14, 2))
            row = ttk.Frame(self.db_action_area)
            row.pack(fill="x")
            self.root_pw_var = tk.StringVar()
            self.root_pw_entry = ttk.Entry(row, textvariable=self.root_pw_var, show="•", width=30)
            self.root_pw_entry.pack(side="left")
            ttk.Checkbutton(
                row, text="显示", command=self._toggle_pw_visibility, takefocus=False,
            ).pack(side="left", padx=8)
            self.connect_btn = ttk.Button(row, text="连接并自动建库", command=self._start_connect)
            self.connect_btn.pack(side="left", padx=8)
            self.db_feedback = ttk.Label(self.db_status_area, text="", wraplength=520)
            self.db_feedback.pack(anchor="w", pady=(10, 0))
            self._build_advanced(self.db_status_area)
            self.root_pw_entry.focus_set()
        else:
            service = find_mysql_service()
            if service:
                ttk.Label(
                    self.db_status_area,
                    text=f"⚠ 已安装 MySQL（服务 {service}），但服务没有启动。",
                ).pack(anchor="w")
                row = ttk.Frame(self.db_action_area)
                row.pack(anchor="w", pady=(12, 0))
                ttk.Button(
                    row, text="一键启动服务（会弹出管理员确认）",
                    command=lambda: self._start_service(service),
                ).pack(side="left")
                ttk.Button(row, text="重新检测", command=self._refresh_db_status).pack(side="left", padx=8)
                ttk.Label(
                    self.db_status_area,
                    text="启动失败的话：开始菜单搜「服务」，找到 MySQL 开头的服务手动启动。",
                    style="Hint.TLabel",
                ).pack(anchor="w", pady=(10, 0))
            else:
                self._render_install_guide()
            self._build_advanced(self.db_status_area)

    def _toggle_pw_visibility(self) -> None:
        self.root_pw_entry.configure(show="" if self.root_pw_entry.cget("show") else "•")

    def _render_install_guide(self) -> None:
        ttk.Label(self.db_status_area, text="✗ 未检测到本机 MySQL。", foreground=ERR_RED).pack(anchor="w")
        ttk.Label(
            self.db_status_area,
            text="安装只需一步（推荐，复制到命令提示符/PowerShell 回车即可）：",
        ).pack(anchor="w", pady=(12, 4))
        row = ttk.Frame(self.db_status_area)
        row.pack(anchor="w")
        ttk.Label(row, text=WINGET_CMD, font=(YUI, 10, "bold"), foreground=INDIGO).pack(side="left")
        ttk.Button(row, text="复制", width=6, command=lambda: self._copy(WINGET_CMD)).pack(side="left", padx=8)
        row2 = ttk.Frame(self.db_status_area)
        row2.pack(anchor="w", pady=(8, 0))
        ttk.Button(
            row2, text="打开官网下载页", command=lambda: webbrowser.open(MYSQL_DOWNLOAD),
        ).pack(side="left")
        ttk.Button(
            row2, text="我装好了，重新检测", command=self._refresh_db_status,
        ).pack(side="left", padx=8)
        ttk.Label(
            self.db_status_area,
            text="安装时让你设置密码的那一步请牢记（就是本页要填的 root 密码）；端口保持默认 3306 即可。",
            style="Hint.TLabel", wraplength=520,
        ).pack(anchor="w", pady=(10, 0))

    def _build_advanced(self, parent: ttk.Frame) -> None:
        """高级方式：已有数据库/非默认端口时直接粘连接串。默认收起。"""
        self.adv_visible = False
        toggle = ttk.Label(
            parent, text="▸ 已有数据库？直接填连接串（高级）", foreground=INDIGO, cursor="hand2",
        )
        toggle.pack(anchor="w", pady=(10, 0))
        body = ttk.Frame(parent)

        def flip() -> None:
            self.adv_visible = not self.adv_visible
            toggle.configure(text="▾ 已有数据库？直接填连接串（高级）" if self.adv_visible
                             else "▸ 已有数据库？直接填连接串（高级）")
            if self.adv_visible:
                body.pack(fill="x", pady=(4, 0))
            else:
                body.pack_forget()

        toggle.bind("<Button-1>", lambda _e: flip())
        ttk.Label(
            body, text="粘贴完整连接串（mysql+pymysql://用户:密码@主机:端口/库名）：", style="Hint.TLabel",
        ).pack(anchor="w")
        self.adv_url_var = tk.StringVar(value=self.prefill.get("DATABASE_URL", ""))
        ttk.Entry(body, textvariable=self.adv_url_var, width=62).pack(anchor="w", pady=(2, 4))
        ttk.Button(body, text="使用此连接", command=self._use_advanced_url).pack(anchor="w")

    def _use_advanced_url(self) -> None:
        url = self.adv_url_var.get().strip()
        if not re.match(r"^mysql(\+pymysql)?://", url):
            self._db_feedback(f"连接串格式不对：应以 mysql+pymysql:// 开头。当前：{url[:60]}", error=True)
            return
        if url.startswith("mysql://"):
            url = url.replace("mysql://", "mysql+pymysql://", 1)
        self.database_url = url
        self.db_source = "使用你提供的连接串"
        self._db_ok()

    def _start_connect(self) -> None:
        pw = self.root_pw_var.get()
        self.connect_btn.configure(state="disabled")
        self.db_feedback.configure(text="正在连接并自动建库…（几秒钟）", foreground=MUTED)

        def worker() -> None:
            try:
                url = provision_database(pw)
            except Exception as exc:  # noqa: BLE001 — 统一转成可读提示
                # exc 在 except 块结束即被删除，必须用默认参数在创建时绑定值
                self.root.after(0, lambda e=exc: self._connect_failed(e))
            else:
                self.root.after(0, lambda: self._connect_ok(url))

        threading.Thread(target=worker, daemon=True).start()

    def _connect_ok(self, url: str) -> None:
        self.database_url = url
        self.db_source = f"自动建库（账号 {DB_USER}，密码已自动生成写入配置，无需记忆）"
        self._db_ok()

    def _connect_failed(self, exc: Exception) -> None:
        self.connect_btn.configure(state="normal")
        self._db_feedback(friendly_db_error(exc), error=True)

    def _db_ok(self) -> None:
        self._clear(self.db_action_area)
        ttk.Label(
            self.db_status_area,
            text=f"✓ 数据库就绪：{mask_url(self.database_url or '')}",
            foreground=OK_GREEN, wraplength=520,
        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(self.db_status_area, text=self.db_source, style="Hint.TLabel").pack(anchor="w")
        self.db_next_btn.configure(state="normal")

    def _db_feedback(self, text: str, error: bool = False) -> None:
        # 反馈标签可能尚未创建（未装 MySQL 分支的高级方式）或已被刷新销毁 → 按需重建
        if (not hasattr(self, "db_feedback")
                or self.db_feedback is None
                or not self.db_feedback.winfo_exists()):
            self.db_feedback = ttk.Label(self.db_status_area, text="", wraplength=520)
            self.db_feedback.pack(anchor="w", pady=(8, 0))
        self.db_feedback.configure(text=text, foreground=ERR_RED if error else MUTED)

    def _start_service(self, service: str) -> None:
        start_mysql_service(service)
        ttk.Label(
            self.db_status_area, text="正在启动服务…（首次启动约十几秒）", foreground=MUTED,
        ).pack(anchor="w", pady=(8, 0))

        def poll(tries: int = 0) -> None:
            if mysql_port_open():
                self._refresh_db_status()
                return
            if tries < 20:
                self.root.after(900, lambda: poll(tries + 1))
            else:
                self._db_feedback("服务迟迟未启动。请手动启动后再点「重新检测」。", error=True)

        poll()

    def _copy(self, text: str) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    # ---- 第 2 屏：模型 Key ----

    def _build_model(self) -> None:
        f = self.frames["model"]
        self._step_header(f, "第 2 步", "AI 模型 Key（可跳过）")
        ttk.Label(
            f, text="填入 DeepSeek API Key 后即可与真实模型对话；\n"
                    "不填也能用（内置演示回复），之后可在「设置 → 模型」随时补。",
            justify="left",
        ).pack(anchor="w", pady=(0, 12))
        self.key_var = tk.StringVar(value=self.prefill.get("LLM_API_KEY", ""))
        row = ttk.Frame(f)
        row.pack(fill="x")
        ttk.Label(row, text="API Key：").pack(side="left")
        ttk.Entry(row, textvariable=self.key_var, show="•", width=42).pack(side="left", padx=6)
        ttk.Button(f, text="去 DeepSeek 官网申请 Key", command=lambda: webbrowser.open(DEEPSEEK_CONSOLE)).pack(
            anchor="w", pady=(10, 0))
        nxt = ttk.Frame(f)
        nxt.pack(fill="x", side="bottom", pady=(18, 0))
        ttk.Button(nxt, text="跳过，稍后再说", command=self._finish).pack(side="left")
        ttk.Button(nxt, text="下一步 →", style="Big.TButton", command=self._finish).pack(side="right")

    # ---- 第 3 屏：完成 ----

    def _build_done(self) -> None:
        f = self.frames["done"]
        self._step_header(f, "第 3 步", "完成")
        self.done_summary = ttk.Frame(f)
        self.done_summary.pack(fill="x", pady=(0, 6))
        ttk.Label(
            f, text="配置已写入 .env 并收紧了文件权限。以后想改：运行 Proteus.exe --setup 可再次打开本向导。",
            style="Hint.TLabel", wraplength=520,
        ).pack(anchor="w")
        big = ttk.Button(f, text="启动 Proteus →", style="Big.TButton", command=self._launch)
        big.pack(anchor="w", pady=(18, 0))

    def _finish(self) -> None:
        """写出 .env（模板 + 本向导收集的两项），显示完成页。"""
        template = self.repo_root / ".env.example"
        if not template.exists():
            self._db_feedback("找不到 .env.example 模板，无法写出配置。", error=True)
            return
        write_env_file(self.env_path, template, self.database_url or "", self.key_var.get())
        self._clear(self.done_summary)
        ttk.Label(self.done_summary, text=f"✓ 数据库：{mask_url(self.database_url or '')}",
                  foreground=OK_GREEN, wraplength=520).pack(anchor="w")
        key = self.key_var.get().strip()
        ttk.Label(
            self.done_summary,
            text="✓ 模型 Key：已保存" if key else "－ 模型 Key：已跳过（演示模式，可随时在设置里补）",
            foreground=OK_GREEN if key else MUTED,
        ).pack(anchor="w", pady=(4, 0))
        self.show("done")

    def _launch(self) -> None:
        self.result = self.env_path
        self.root.destroy()

    def _on_close(self) -> None:
        # 直接关窗：.env 已写出（走到第 3 屏之前会先写）就交给 run.py 继续启动
        self.root.destroy()

    def run(self) -> Path | None:
        self.root.mainloop()
        return self.result


def ensure_env_file(env_path: Path, repo_root: Path, force: bool = False) -> Path | None:
    """run.py 入口：.env 缺失（或 force）时弹向导；返回最终的 .env 路径或 None。"""
    if env_path.exists() and not force:
        return env_path
    prefill: dict[str, str] = {}
    if env_path.exists():
        try:
            prefill = extract_prefill(env_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 — 读不出预填就当空白配置
            prefill = {}
    try:
        wizard = _Wizard(env_path, repo_root, prefill)
    except Exception as exc:  # noqa: BLE001 — 无 GUI 环境兜底
        print(f"无法打开图形向导：{exc}")
        print("请手动复制 .env.example 为 .env 并编辑 DATABASE_URL / LLM_API_KEY。")
        return None
    wizard.run()
    # 配置就绪（本次向导写出，或 --setup 中途放弃但原有配置仍可用）→ 继续启动
    if env_path.exists() and _looks_ready(env_path):
        return env_path
    return None


def _read_url(env_path: Path) -> str:
    try:
        return extract_prefill(env_path.read_text(encoding="utf-8")).get("DATABASE_URL", "")
    except Exception:  # noqa: BLE001
        return ""


def _looks_ready(env_path: Path) -> bool:
    """粗判 .env 可用：DATABASE_URL 已替换为真实连接串。"""
    url = _read_url(env_path)
    return bool(url) and "password" not in url
