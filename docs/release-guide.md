# 打包 exe 并发布到 GitHub（v0.9）

本文教你如何把 Proteus 打包成**单文件 exe**，并发布到 GitHub Release 供任何人下载、双击即用。

## 0. 前置

- Windows 本机：Python 3.12、Node.js、MySQL（**构建** exe 不需要 MySQL，**运行**需要）。
- 后端依赖已装（含打包器）：`cd backend && pip install -e ".[dev]"`。
- 前端已构建：`cd frontend && npm install && npm run build`。
- 构建安装包（可选）：Inno Setup 6，`winget install JRSoftware.InnoSetup`。

## 1. 打包 exe

在**仓库根目录**执行：

```powershell
.\.venv\Scripts\python.exe scripts\build_exe.py
```

产物：`dist/Proteus.exe`（单文件，几十 MB）。`build/` 是中间产物，已 gitignore。

## 2. 打包安装器（可选发布物）

安装器（`installer/proteus.iss`，Inno Setup 6）把上面的便携 exe 作为**唯一安装内容**，不重复打包：

```powershell
.\.venv\Scripts\python.exe scripts\build_installer.py
```

产物：`dist/Proteus-Setup-<版本>.exe`。行为设计：per-user 安装到
`%LOCALAPPDATA%\Programs\Proteus`（**全程无 UAC**），带开始菜单/桌面快捷方式与卸载器；
运行期数据（`.env` 与 `data/`）仍在 exe 旁 = 安装目录内，卸载**默认保留**用户数据（完成时提示）。
脚本结束时打印两个发布物的 **SHA256**（可直接贴进 Release 说明供用户校验）。

## 3. 本地自测（模拟用户）

1. 把 `dist/Proteus.exe` 复制到一个**干净目录**（模拟新用户）。
2. 双击运行：首次弹出**图形配置向导**——自动检测 MySQL（未装给出 winget 一行安装命令）、填一次 root 密码即自动建库建专用账号、模型 Key 可跳过 → 点「启动」。
3. 确认浏览器自动打开 `http://127.0.0.1:8000`，且能正常对话（未填 Key 走演示回复）。
4. 重开向导改配置：`Proteus.exe --setup`（现有配置自动预填）；若提示「数据库迁移失败」，先用 --setup 检查数据库配置。

## 4. 发布到 GitHub（网页版）

1. 提交并推送代码：

   ```powershell
   git add -A
   git commit -m "feat: ..."
   git push
   ```

2. 打 tag 并推送（建议 `v0.9.1`）：

   ```powershell
   git tag v0.9.1
   git push origin v0.9.1
   ```

3. 打开仓库页面 → **Releases** → **Draft a new release**。
4. 「Choose a tag」选 `v0.9.1`；标题填 `v0.9.1`；说明里贴本次更新点。
5. **Attach binaries** 上传 `dist/Proteus.exe` 与 `dist/Proteus-Setup-<版本>.exe`（后者若已构建）。
6. 点 **Publish release**。

## 5. 发布到 GitHub（gh CLI，更快）

```powershell
gh auth login
gh release create v0.9.6 dist/Proteus.exe dist/Proteus-Setup-0.9.6.exe --title "v0.9.6" --notes "桌面安装包首秀（中文向导、per-user 免管理员）；SHA256 见下方校验和"
```

## 6. 注意事项

- **exe 仍依赖本机 MySQL**：下载者需自备 MySQL 并建库（见 README「初始化数据库」）。要彻底免依赖，得换 SQLite/嵌入式数据库，属后续工作。
- **SmartScreen**：未签名 exe 首次运行 Windows 可能提示「未知发布者」，点「更多信息 → 仍要运行」即可；要消除需购买代码签名证书（个人阶段可先不签）。
- **SHA256 校验**：`build_installer.py` 收尾会打印便携 exe 与安装包的 SHA256——把两行贴进 Release 说明；下载者可用 `Get-FileHash <文件> -Algorithm SHA256` 核对完整性。
- **别提交**：`dist/`、`build/` 已在 `.gitignore`；`.env` 含密钥绝不提交。
- **开源**：仓库已含 `LICENSE`（MIT），发布时保留即可；`.env.example` 是公开模板，不含真实密钥。

> 进阶：想要「推送 tag 自动构建 exe 并附到 Release」，可加一个 GitHub Actions（Windows 流水线跑 `build_exe.py`）。需要的话我再补。
