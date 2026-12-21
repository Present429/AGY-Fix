<div align="center">

<img src="assets/agyfix_256.png" alt="AGY Fix Logo" width="96" />

# AGY Fix

**Windows 本地 Antigravity 系列兼容性修复工具（简体中文 / English）**

*A local Windows compatibility repair tool for Antigravity Manager, CLI, IDE, and VS Code Extension.*

[![Version](https://img.shields.io/badge/version-1.0.0-2563eb.svg)](../../releases/tag/v1.0.0)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-0f172a.svg)](#下载与使用)
[![License](https://img.shields.io/badge/license-GPL--3.0-10b981.svg)](LICENSE)

**简体中文** · [English](README_EN.md)

</div>

---

> [!IMPORTANT]
> 本项目为独立第三方开源工具，**与 Google LLC、Alphabet Inc.、Microsoft Corporation 无任何关联**，仅用于个人学习、研究与兼容性调试。会直接修改本地程序文件，不保证免于服务端限制或账号封禁。使用前请完整阅读 [免责声明（v2）](DISCLAIMER.md)（[English](DISCLAIMER_EN.md)）。

## 简介

**AGY Fix** 是一个仅在 Windows 本机运行、无第三方运行时依赖（Python 标准库 + Tkinter + Pillow 界面渲染）的图形化修复工具，用于自动识别、修复并可逆回滚 Antigravity 相关组件的本地资格/授权门禁。

## 下载与使用

前往本仓库 [**Releases v1.0.0**](../../releases/tag/v1.0.0) 下载：

| 发行物 | 文件名 | 大小 | 说明 |
|---|---|---|---|
| **安装版（推荐）** | `AGYFix-Setup-1.0.0.exe` | ~18.0 MB | Inno Setup 安装向导，支持中/英双语选择、自选目录（末级非 `AGY Fix` 时自动创建同名子文件夹）、多 DPI 高清向导图、免解压快速启动、开始菜单/可选桌面快捷方式与正规卸载 |
| **便携版** | `AGY Fix.exe` | ~21.8 MB | 单文件双击即用，无需安装 |

> 提示：由于为未做商业代码签名的 PyInstaller 构建产物，部分杀毒软件可能产生启发式误报。你也可以核对 Release 页的 SHA256 或直接从源码运行：`python src/AGYFix.py`。

## 核心特性

- **4 类目标自动定位与修复**：
  | 目标 | 文件 | 机制 |
  |---|---|---|
  | Antigravity 主程序 | `resources\bin\language_server.exe` | x64 3 变体静态门禁 + Go `pclntab` **动态门禁引擎** |
  | Antigravity CLI | `~/.gemini/bin/agy.exe` | x64 2 变体静态门禁 + 字符串交叉引用 **动态门禁引擎** |
  | Antigravity IDE | `…\Antigravity IDE\resources\app\out\main.js` | JS 文本规则（`isGoogleInternal → true`） |
  | VS Code 扩展 | `google.google-antigravity-*\extension.js` | 3 组规则自动选组（旧版 / 1.14+ 字面 / 标识符无关通用兜底 + `.agybak` 双条件守卫） |
- **三层安全回滚与全部还原**：
  1. **Tier 1**：`.agybak` 整文件备份（校验非补丁态与二进制大小一致，防止旧备份覆盖新版本）
  2. **Tier 2**：明文 JSON 轻量级撤销日志（`%APPDATA%\.agyfix\undo\<target>.json`，校验 `before/after` SHA256；即使 `.agybak` 被删/污染仍可比特级无损回滚）
  3. **Tier 3**：无备份/日志时显式确认的尽力逆向移除（`agy` 内联门禁与 VS Code 注入守卫可逆；`manager` 因 `je rel8` 位移字节丢失安全拒绝盲改）
- **外部规则库（`rules.json`）**：支持 `%APPDATA%\.agyfix\rules.json`（`agyfix-rules-1` schema）追加门禁/JS 规则，可选配置 `https://` 远程更新源（≤1 MB、校验通过才原子写入）。
- **现代高 DPI 双语界面**：
  - 完整 **简体中文 / English** 与 **浅色 / 深色 / 跟随系统** 主题即时切换
  - Per-Monitor DPI 缩放（100%–250%）、PIL 4× 超采样透明圆角渲染、窄窗口自动换行
  - 可滚动设置弹窗（含 `ⓘ` 悬停说明提示）：语言、主题、`rules_url` 管理、启动自动扫描、记住窗口位置、动态引擎开关、占用结束重试、Undo Journal 开关、重置自定义路径、网络诊断超时
- **启动提速与单实例保护**：Win32 互斥体防多开（重复点击唤醒已有窗口）、并行线程池逐卡实时刷新、`mmap` 零拷贝大文件扫描、`agy` 版本缓存持久化、打包排除无用包 `numpy`。
- **网络诊断与复制诊断信息**：内置 4 个 Google 官方端点 TLS 握手探测，区分“补丁问题”与“网络/代理问题”。
- **正式免责声明（v2）**：首次启动需滚动读完并同意（12 节中英双语全量同步）。

## 外部规则库（`rules.json`）

```json
{
  "$schema": "agyfix-rules-1",
  "binary_gates": [
    {
      "target": "manager",
      "name": "示例门禁名",
      "sig": "\\x80\\x78\\x08\\x00\\x74.",
      "patched": "\\xc6\\x40\\x08\\x01\\x90\\x90",
      "fix": "c64008019090",
      "offset": 0
    }
  ],
  "js_rules": [
    {
      "target": "vscode",
      "name": "示例 JS 规则",
      "pat": "ANCHOR_REGEX",
      "done": "PATCHED_MARKER",
      "repl": "REPLACEMENT_TEXT",
      "keep_anchor": false
    }
  ]
}
```

## 项目目录结构

```text
AGY-Fix/
├─ src/AGYFix.py               主程序源码（单文件 Tkinter）
├─ assets/                     高清图标与品牌素材（agyfix.ico / agyfix_512/256/40.png）
├─ build_config/               PyInstaller spec 与 version_info.txt
├─ installer/                  Inno Setup 7 脚本、双语免责声明与 images/ 多 DPI 向导图
├─ tests/test_core.py          核心逻辑测试（无需 GUI）
├─ build_installer.ps1         一键构建脚本（便携版 + 免解压目录包 + 安装包）
├─ DISCLAIMER.md / DISCLAIMER_EN.md
├─ LICENSE                     GPL-3.0
└─ README.md / README_EN.md
```

## 从源码运行与构建

直接下载 Releases 中的安装包或便携版即可运行，无需安装以下环境；下文仅用于从源码运行或自行重新打包。

```powershell
# 运行源码（需要带 Tkinter 的 Python 与 Pillow）
python src/AGYFix.py

# 可选参数：临时指定语言 / 主题 / 查看版本
python src/AGYFix.py --lang en
python src/AGYFix.py --version

# 运行核心回归测试（无需 GUI）
python tests/test_core.py

# 一键构建便携版 + 安装包（需安装 PyInstaller 与 Inno Setup 7）
.\build_installer.ps1
```

## 开源许可与致谢

本项目按 **GNU GPL-3.0** 协议发布，详见 [LICENSE](LICENSE)。签名规则与部分定位思路参考并致谢：
- `AvenCores/open-antigravity-patcher`（GPL-3.0）
- `QNIX-Dev/eligibility-antigravity-patcher`（MIT）

## 免责声明

使用本软件即表示您已阅读并同意 [DISCLAIMER.md](DISCLAIMER.md)（[English](DISCLAIMER_EN.md)）的全部条款。本软件免费开源、按“现状”提供、无任何担保，风险自担。
