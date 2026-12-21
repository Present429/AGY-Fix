# -*- coding: utf-8 -*-
"""
AGY Fix — Antigravity / Antigravity CLI 一键修复工具

作用：
  1. 自动定位已安装的 Antigravity 后端 (language_server.exe) 和 CLI (agy.exe)
  2. 识别它们是否已被打过兼容性补丁、是否是需要修复的未打补丁状态
  3. 一键写入补丁（先自动备份为 .agybak），或从备份还原
  4. 实时日志、进度、结果复核；内置网络自检，区分“补丁失效”还是“网络不通”

仅使用 Python 标准库，Windows 下可用 PyInstaller 打包为单文件窗口程序。
"""

from __future__ import annotations

import bisect
import concurrent.futures
import filecmp
import glob
import hashlib
import json
import mmap
import os
import queue
import re
import shutil
import socket
import ssl
import struct
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, List, Optional, Tuple, Union

try:  # 高 DPI 下字体清晰
    import ctypes

    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

HOME = os.path.expanduser("~")
LOCALAPPDATA = os.environ.get("LOCALAPPDATA", "")
APPDATA = os.environ.get("APPDATA", "")

APP_VERSION = "1.0.0"  # 开发期间版本号保持 1.0.0
REPO_URL = "https://github.com/Present429/AGY-Fix"
ISSUES_URL = f"{REPO_URL}/issues"
RELEASES_URL = f"{REPO_URL}/releases"
RELEASES_API_URL = "https://api.github.com/repos/Present429/AGY-Fix/releases/latest"
SUPPORTED_LANGS = ("zh", "en")
LANG = "zh"  # 当前界面语言：zh / en（运行时可切换）
UI_SCALE = 1.0  # 高 DPI 缩放系数（运行时按系统 DPI 计算，所有像素尺寸统一乘以该系数）
# 签名规则与定位思路参考 GPL-3.0 项目 AvenCores/open-antigravity-patcher（及
# QNIX-Dev/eligibility-antigravity-patcher，MIT）；本程序自身按 GPL-3.0 分发。

DISCLAIMER_VERSION = "2"
DISCLAIMER_TEXT_ZH = """AGY Fix 免责声明与使用须知（v2）

生效日期：2026 年 12 月 20 日
适用范围：AGY Fix 源代码、便携版可执行文件、安装程序、文档及全部衍生组件（以下统称“本软件”）

请在使用本软件前完整、审慎阅读本声明与使用须知（以下简称“本声明”）。如您不同意本声明中的任何条款，请立即停止下载、安装、运行或分发本软件，并通过备份恢复已修改的文件或将本软件彻底卸载。

一、软件性质与合法用途限定
1. 本软件为独立开发的第三方本地文件检测、分析与兼容性调试工具，仅面向个人学习、学术研究、软件兼容性排查及安全技术交流之目的提供。
2. 本软件并非任何官方产品的替代品、附属组件、插件、补丁服务或商业解决方案，亦不提供任何形式的软件破解、盗版分发、账号共享、凭证窃取、付费功能解锁、绕过订阅收费或在线服务代充等服务，不构成任何明示或默示的商业承诺。
3. 本软件仅应在您合法拥有所有权或正当使用授权的计算机设备、操作系统及软件副本上运行。

二、无关联关系与商标声明
1. 本软件及开发者与 Google LLC、Alphabet Inc.、Microsoft Corporation 及其任何关联公司、子公司、分支机构或项目团队（含 Antigravity、Gemini、Visual Studio Code 等相关团队）均不存在任何隶属、合伙、雇佣、代理、授权、赞助、认证、推荐或背书关系。
2. 本软件、界面、文档及代码中提及的 Google、Antigravity、Gemini、VS Code、Cursor、Windsurf、Windows 等名称、产品标识及商标，其全部知识产权与权利均归各自权利人所有，此处仅作客观、指示性引用，用于指明本软件所兼容或分析的本地文件对象与技术环境。

三、技术原理与底层文件修改告知
1. 本软件在获得您的明确操作指令（如点击“立即修复”或“一键全部修复”）后，将直接对本机指定目标文件实施底层修改：
   （1）二进制目标（如 language_server.exe、agy.exe）：通常修改 4 至 6 字节机器指令，将本地资格或授权校验分支调整为“通过”；
   （2）脚本文本目标（如 IDE 的 main.js、VS Code 扩展的 extension.js）：通过文本规则修改本地校验表达式或注入防止自动覆盖已修补文件的安装守卫代码。
2. 上述操作系对目标软件本体的直接变更，并非一般意义上的配置文件修改、插件扩展、主题调整或启动参数设置。
3. 当内置静态特征规则未命中且您在设置中启用“二进制动态门禁引擎”时，本软件会基于跨版本相对稳定的结构锚点（如字符串交叉引用或函数符号表）现场推导定位候选门禁字节。若无法唯一确认或存在冲突，本软件将拒绝写入，但这并不意味着绝对排除误判风险。
4. 为降低误操作风险，本软件会在修改前自动在目标文件旁创建 .agybak 备份，并可在您启用“撤销日志（Undo Journal）”时记录明文 JSON 差异日志，支持按三层策略（有效备份 → 撤销日志 → 特定目标的可选逆向移除）执行回滚。但请注意：若无有效备份或撤销日志，部分目标（如 language_server.exe）因原条件跳转位移字节已被覆写，无法无损逆向还原，仅能通过目标软件的官方安装包或更新机制恢复。

四、系统完整性、兼容性与安全软件风险
1. 修改目标可执行文件或脚本会导致其数字签名失效、文件哈希值变更。此种变更可能触发操作系统安全机制、杀毒软件、端点检测与响应（EDR）工具、企业终端管理策略或目标软件自身的完整性校验，造成告警、拦截、隔离、拒绝启动或运行受限。
2. 由于未签名打包工具（如 PyInstaller 单文件/目录程序）及本地二进制修改行为的特性，本软件自身亦可能被部分安全软件基于启发式规则误报为潜在风险程序。您应自行核实来源（如校验开源代码与官方构建哈希）并审慎评估是否继续使用。
3. 底层修改可能导致目标程序崩溃、异常退出、功能缺失、行为不可预期，甚至造成本地配置或数据损坏、丢失。
4. 目标软件的自动更新可能会覆写本软件所作修改，并导致既有的 .agybak 备份过期、失效或被污染（例如被其他工具重复修补覆盖）。本软件不保证对任何特定版本、操作系统环境或未来更新持续有效。

五、账号、订阅与服务端风险（不保证免于封禁）
1. 本软件仅在用户本地设备修改程序分支判断，不会、亦无能力访问、篡改或干预任何远程服务器上的数据、风控策略、调用配额、订阅权限、区域判定或账号状态。
2. 远程服务端仍可基于账号异常、IP/网络环境、地区限制、订阅状态、使用频率或安全风控等任何理由，随时实施拒绝请求、限流、降级、临时冻结、永久封禁或终止服务。
3. 使用本软件可能违反您与 Google 或其他服务提供商之间签署的服务条款（ToS）、产品使用条款、最终用户许可协议（EULA）或可接受使用政策（AUP）。
4. 您明确知悉并自愿承担使用本软件可能导致的全部账号与服务风险，包括但不限于账号警告、功能受限、服务中断、账号停用或永久封禁、订阅权益失效且不予退款、云端或本地数据无法访问等。开发者对此不作任何保证，亦不承担任何赔偿或恢复义务。
5. 本软件不保证能够绕过任何服务端限制，亦不声明或暗示使用者可借此获取任何付费、教育、企业或特定地区专属权益。

六、隐私保护、网络连接与外部规则库声明
1. 本软件在设计上不收集、不上传、不存储、不向开发者或任何第三方发送您的账号信息、身份凭据、本地文件路径、诊断日志、硬件指纹或使用遥测数据；全部检测、备份、修改与回滚操作均在您的本地设备内离线完成。
2. 本软件仅在以下明确、可选的情形下产生出站网络通信：
   （1）“网络诊断”功能：由您主动点击触发，仅向预设的 4 个 Google 官方域名发起标准 TLS 握手以测试连通性与延迟，不发送账号令牌或业务数据；
   （2）“外部规则库远程更新”功能：仅在您主动于配置或设置中填入 https:// 地址后生效，软件会从该指定地址拉取 rules.json（大小上限 1 MB 且须通过基础 JSON 结构校验）。
3. 若您自行编写、导入或订阅任何第三方提供的 rules.json 外部规则文件，相关规则的来源合法性、准确性、安全性及由此引发的一切修改结果与损害均由您及规则提供方自行承担；开发者不对任何外部规则内容进行审核或背书。
4. 通过“复制诊断信息”生成的内容仅写入您的系统剪贴板，是否向他人分享该内容由您自行决定；分享前请自行检查并隐去您认为敏感的路径或环境信息。

七、使用者合规义务
1. 您有责任在使用本软件前自行确认相关行为是否符合您所在国家或地区的现行法律法规，包括但不限于网络安全与计算机信息系统安全法规、著作权法与技术保护措施相关规定、数据保护法规及合同约定。
2. 若您在企业、学校或其他组织的受管设备或网络环境中使用本软件，您应自行确认是否已取得管理员授权及是否符合所在组织的 IT 安全合规政策。
3. 因违反法律法规、监管要求、第三方合同条款或组织政策而产生的一切行政、民事或刑事法律责任，均由使用者独立承担。

八、无担保声明（AS IS）
在适用法律允许的最大范围内，本软件按“现状”（AS IS）及“可用状态”（AS AVAILABLE）提供，不附带任何明示、默示或法定的保证或条件，包括但不限于适销性、特定用途适用性、结果准确性、可靠性、兼容性、不侵权、无错误、无中断或不含缺陷及安全隐患的保证。即使开发者曾被告知可能存在缺陷或风险，本条仍适用。若您所在法域不允许排除特定法定默示保证，则该等保证仅以适用法律强制规定的最低范围为限。详见 GNU GPL-3.0 第 15 条（Disclaimer of Warranty）。

九、责任限制与损害豁免
在适用法律允许的最大范围内，本软件的开发者、贡献者、维护者及任何分发者在任何情形下（无论基于合同、侵权、过失、严格责任或其他任何法律理论），均不对因下载、安装、使用、无法使用、误用本软件或依赖本软件输出结果而引起的或与之相关的任何直接、间接、偶然、特殊、示范性、惩罚性或后果性损害承担任何责任，包括但不限于：
- 账号被限制、停用、封禁或订阅费用与权益损失；
- 数据损坏、丢失、泄露或无法恢复；
- 操作系统、设备、软件或网络环境故障、崩溃及安全告警；
- 业务中断、时间成本、替代方案采购费用、预期收益或商誉损失；
- 因第三方外部规则、杀软拦截、目标软件更新或网络环境引发的衍生损失。
即使开发者已被事先告知发生上述损害的可能性，本责任限制依然有效。若适用法律不允许完全豁免上述某些责任，相关责任应限制在法律允许的最低限度内。详见 GNU GPL-3.0 第 16 条（Limitation of Liability）。

十、开源许可、第三方致谢与再分发约束
1. 本软件依据 GNU 通用公共许可证第 3 版（GNU GPL-3.0，全文见随附 LICENSE 文件）发布与分发。
2. 本软件的签名规则及部分技术定位思路参考并致谢以下开源项目：
   - AvenCores/open-antigravity-patcher（GPL-3.0）
   - QNIX-Dev/eligibility-antigravity-patcher（MIT）
3. 任何个人或组织在复制、修改或再分发本软件（含源代码或编译产物）时，必须严格遵守 GNU GPL-3.0 协议要求，包括但不限于提供对应的完整源代码、保留版权与开源协议文本、标明修改记录，且不得删除、隐藏、弱化或篡改本免责声明及上述致谢信息。

十一、免费提供声明与反欺诈提示
本软件为完全免费、开源的工具，开发者不提供任何形式的“付费解锁”、“付费修复”、“有偿解封”或商业代维服务。任何机构或个人以本软件名义向您收取费用或收集账号密码的行为均与本软件开发者无关，请提高警惕，谨防受骗。

十二、条款更新、可分割性与同意机制
1. 开发者保留根据技术演进、法律合规需要或项目状态随时修订本声明的权利。修订后的最新版本将随源码 DISCLAIMER.md 及软件内置“免责声明”弹窗同步发布（版本号随之递增）。
2. 如本声明中的任何条款被有管辖权的法院或主管机构认定为无效、非法或不可执行，该条款应在最小必要范围内予以解释或剔除，且不影响本声明其余条款的合法性、效力与可执行性。
3. 本声明各节标题仅为方便阅读而设，不影响条款本身的解释或法律效力。
4. 如中文文本与英文文本（DISCLAIMER_EN.md）存在表述差异，在法律适用上以中文文本为准；对非中文用户，英文文本仅供参考对照。
5. 当您执行以下任一行为——包括但不限于安装、启动或运行本软件（含便携版、安装版及源代码），在弹窗中点击“我已阅读并同意”，或调用修复/还原/规则更新功能——即视为您已完整阅读、充分理解并无条件接受本声明的全部内容。如您不同意本声明，请立即退出并卸载本软件。"""

DISCLAIMER_TEXT_EN = """AGY Fix Disclaimer and Terms of Use (v2)

Effective Date: December 20, 2026
Scope: AGY Fix source code, portable executable, installer, documentation, and all derivative components (collectively, the "Software")

Please read this Disclaimer and Terms of Use (this "Disclaimer") carefully and in full before using the Software. If you do not agree with any provision of this Disclaimer, please immediately stop downloading, installing, running, or distributing the Software, restore any modified files from backup, and uninstall the Software.

1. Nature of the Software and Permitted Purpose
1.1 The Software is an independently developed, third-party local file inspection, analysis, and compatibility debugging tool provided solely for personal learning, academic research, software compatibility troubleshooting, and technical security exchange.
1.2 The Software is not an official replacement, add-on, plugin, patch service, or commercial solution for any third-party product. It does not provide software cracking, piracy distribution, account sharing, credential theft, paid-feature unlocking, subscription bypass, or online recharge services, and makes no express or implied commercial commitment.
1.3 The Software must only be used on computing devices, operating systems, and software copies that you legally own or are duly authorized to use.

2. No Affiliation and Trademark Notice
2.1 The Software and its developer have no affiliation, partnership, employment, agency, authorization, sponsorship, certification, endorsement, or approval relationship with Google LLC, Alphabet Inc., Microsoft Corporation, or any of their affiliates, subsidiaries, or product teams (including Antigravity, Gemini, and Visual Studio Code teams).
2.2 All names, marks, logos, and trademarks mentioned in the Software, interface, documentation, or code — including Google, Antigravity, Gemini, VS Code, Cursor, Windsurf, and Windows — remain the property of their respective owners. They are referenced strictly for objective, nominative identification of the local files and technical environments targeted or inspected by the Software.

3. Technical Mechanism and Notice of Low-Level Modifications
3.1 Only after your explicit action (such as clicking "Fix Now" or "Fix All"), the Software directly modifies designated local target files:
    (a) Binary targets (e.g., language_server.exe, agy.exe): typically alters 4 to 6 bytes of machine code so that a local eligibility or authorization check branch resolves to "pass";
    (b) Script text targets (e.g., IDE main.js, VS Code extension extension.js): applies text rules to adjust a local check expression or inject an installation guard preventing automatic overwrite of a patched binary.
3.2 These operations alter the target program itself and are NOT ordinary configuration edits, extensions, themes, or runtime flags.
3.3 When built-in static signatures miss and the "binary dynamic gate engine" is enabled in Settings, the Software derives candidate gate locations from relatively stable structural anchors (such as string cross-references or symbol tables). If a match cannot be uniquely confirmed or conflicts exist, the Software refuses to write; however, this does not eliminate all risk of misidentification.
3.4 Before writing, the Software automatically creates a .agybak backup beside the target file and, if Undo Journal is enabled, stores a plain-text JSON diff record supporting three-tier rollback (valid backup -> Undo Journal -> optional reverse unpatch for eligible targets). Without a valid backup or Undo Journal, certain targets (such as language_server.exe, where the original conditional jump displacement bytes are overwritten) cannot be losslessly reversed and must be restored via the target's official installer or updater.

4. System Integrity, Compatibility, and Security Software Risks
4.1 Modifying executable binaries or scripts invalidates digital signatures and changes file hashes. This may trigger warnings, blocking, quarantine, refusal to launch, or restricted execution by operating system protections, antivirus software, endpoint detection and response (EDR) tools, enterprise device management policies, or the target application's own integrity checks.
4.2 Due to the characteristics of unsigned packaged Python tools (e.g., PyInstaller executables) and local binary modification routines, the Software itself may be flagged by heuristic rules of security software as a false positive. You are responsible for verifying the source and build hashes before deciding whether to run it.
4.3 Low-level modifications may cause crashes, unexpected exits, broken features, unpredictable behavior, or corruption and loss of local configuration or data.
4.4 Auto-updates of target software will overwrite patches and may invalidate, replace, or contaminate existing .agybak backups (for example, if another tool re-patches over a backup). The Software makes no guarantee of compatibility with any specific version, OS configuration, or future release.

5. Account, Subscription, and Server-Side Risks (No Guarantee Against Bans)
5.1 The Software alters local branch logic on your device only. It does not and cannot access, alter, or bypass any data, risk-control systems, usage quotas, subscription entitlements, regional checks, or account statuses on remote servers.
5.2 Remote servers may still reject requests, rate-limit, downgrade, temporarily suspend, permanently ban, or terminate accounts and services at any time for any reason, including anomalous activity, IP/network conditions, regional restrictions, subscription status, or risk controls.
5.3 Using the Software may violate Terms of Service (ToS), product terms, End User License Agreements (EULA), or Acceptable Use Policies (AUP) between you and Google or other providers.
5.4 You expressly acknowledge and voluntarily assume all account and service risks, including warnings, feature limitations, service interruptions, suspension or permanent bans, non-refundable subscription losses, and loss of access to cloud or local data. The developer provides no guarantee, remedy, or compensation of any kind.
5.5 The Software does not guarantee bypassing any server-side restriction and does not claim to grant any paid, educational, enterprise, or region-exclusive entitlements.

6. Privacy, Network Activity, and External Rules Notice
6.1 By design, the Software does not collect, upload, store, or transmit account information, credentials, local file paths, diagnostic logs, hardware fingerprints, or usage telemetry to the developer or any third party. All inspection, backup, patching, and rollback operations run locally on your device.
6.2 Outbound network activity occurs ONLY in the following explicit, optional cases:
    (a) "Network Check": triggered solely when you click the button, performing standard TLS handshakes against four preset Google hostnames to measure connectivity and latency without sending tokens or business payloads;
    (b) "External Rules Remote Update": active only if you configure an https:// URL, fetching rules.json (capped at 1 MB and validated against the JSON schema).
6.3 If you author, import, or subscribe to any third-party rules.json file, you and the rule provider bear sole responsibility for its legality, accuracy, safety, and any resulting modifications or damages. The developer neither reviews nor endorses external rule sources.
6.4 Text generated by "Copy Diagnostics" is placed strictly on your system clipboard. Review and redact any sensitive paths or environment details before choosing to share it with others.

7. User Compliance Obligations
7.1 You are solely responsible for determining whether using the Software complies with the applicable laws and regulations of your jurisdiction, including cybersecurity and computer system laws, copyright and anti-circumvention provisions, data protection rules, and contractual obligations.
7.2 On corporate, academic, or otherwise managed devices and networks, you must obtain any required administrator approval and ensure compliance with organizational IT security policies.
7.3 Any administrative, civil, or criminal liability arising from violation of laws, regulations, third-party agreements, or organizational policies rests exclusively with the user.

8. Disclaimer of Warranty (AS IS)
To the maximum extent permitted by applicable law, the Software is provided "AS IS" and "AS AVAILABLE", without warranty or condition of any kind, whether express, implied, or statutory, including but not limited to warranties of merchantability, fitness for a particular purpose, accuracy, reliability, compatibility, non-infringement, freedom from errors, uninterrupted operation, or absence of defects or security issues. This applies even if the developer has been advised of the possibility of defects or risks. Where applicable law prohibits excluding certain statutory implied warranties, such warranties are limited to the minimum extent required by law. See GNU GPL-3.0 Section 15 (Disclaimer of Warranty).

9. Limitation of Liability
To the maximum extent permitted by applicable law, in no event shall the developer, contributors, maintainers, or distributors be liable under any legal theory (contract, tort, negligence, strict liability, or otherwise) for any direct, indirect, incidental, special, exemplary, punitive, or consequential damages arising out of or relating to the download, installation, use, inability to use, misuse of, or reliance upon the Software, including but not limited to:
- Account restrictions, suspensions, bans, or loss of subscription fees and entitlements;
- Data corruption, loss, exposure, or inability to recover data;
- OS, hardware, software, or network failures, crashes, or security alerts;
- Business interruption, time costs, procurement of substitute solutions, lost profits, or loss of goodwill;
- Derivative losses caused by external rules, antivirus blocks, target software updates, or network conditions.
This limitation applies even if the developer was advised of the possibility of such damages. If applicable law restricts full exclusion of certain liabilities, liability is limited to the minimum amount permitted by law. See GNU GPL-3.0 Section 16 (Limitation of Liability).

10. Open Source License, Attributions, and Redistribution
10.1 The Software is licensed and distributed under the GNU General Public License v3.0 (GNU GPL-3.0; full text in the accompanying LICENSE file).
10.2 Signature rules and certain locating concepts reference and credit the following open-source projects:
     - AvenCores/open-antigravity-patcher (GPL-3.0)
     - QNIX-Dev/eligibility-antigravity-patcher (MIT)
10.3 Any copying, modification, or redistribution of the Software (source or binaries) must comply strictly with GNU GPL-3.0, including providing corresponding source code, retaining copyright and license notices, documenting modifications, and NOT removing, obscuring, weakening, or altering this Disclaimer or the attributions above.

11. Free Software Statement and Anti-Fraud Notice
The Software is completely free and open-source. The developer offers no "paid unlock", "paid repair", "paid unban", or commercial maintenance services. Any party charging fees or requesting account credentials in connection with the Software is unaffiliated with the developer. Please remain vigilant against fraud.

12. Updates, Severability, and Acceptance
12.1 The developer reserves the right to revise this Disclaimer as technology, compliance considerations, or project status evolve. The latest version is published in DISCLAIMER.md and inside the in-app Disclaimer dialog (with an incremented version number).
12.2 If any provision of this Disclaimer is held invalid, illegal, or unenforceable by a court or competent authority, that provision shall be construed or severed to the minimum extent necessary without affecting the validity, legality, or enforceability of the remaining provisions.
12.3 Section headings are provided for convenience only and do not affect the interpretation or legal effect of any provision.
12.4 In the event of any discrepancy between the Chinese text (DISCLAIMER.md) and this English text, the Chinese text shall prevail; this English text is provided for reference and comparison.
12.5 By installing, launching, or running the Software (portable, installed, or source code), clicking "I have read and agree", or invoking fix, restore, or rules-update actions, you confirm that you have read, understood, and accepted all provisions of this Disclaimer. If you disagree, please exit and uninstall the Software immediately."""


# ---------------------------------------------------------------------------
# 多语言（i18n）：中文 / English
# ---------------------------------------------------------------------------
STRINGS = {
    "zh": {
        "app_title": "AGY Fix — Antigravity / agy 修复工具",
        "hero_sub": "主程序 · CLI · IDE · VS Code 扩展   状态识别 / 一键修复 / 可回滚",
        "footer": "AGY Fix v{ver}  ·  GPL-3.0  ·  与 Google 无任何关系，仅作学习交流，修改底层文件风险自担",
        "btn_fix_all": "一键全部修复",
        "btn_refresh": "刷新状态",
        "btn_net": "网络诊断",
        "btn_copy_diag": "复制诊断信息",
        "btn_disclaimer": "免责声明",
        "btn_settings": "设置",
        "btn_browse": "浏览…",
        "btn_open_dir": "打开目录",
        "btn_fix_now": "立即修复",
        "btn_restore": "还原备份",
        "btn_fixed": "已修复 ✓",
        "btn_cannot_fix": "无法自动修复",
        "btn_clear": "清空",
        "log_title": "运行日志",
        "ready": "就绪",
        "busy_default": "处理中…",
        "scanning": "正在扫描…",
        "detecting": "正在检测目标状态…",
        "path_label": "路径",
        "chip_ver_dash": "版本 –",
        "chip_size_dash": "大小 –",
        "chip_time_dash": "时间 –",
        "chip_lock": "● 文件被占用",
        "chip_ver": "版本 v{v}",
        "chip_ver_unknown": "版本 未知",
        "chip_size": "大小 {v}",
        "chip_time": "更新 {v}",
        "untitled_path": "（未定位，可点“浏览…”手动选择）",
        "status_patched": "● 已打补丁",
        "status_unpatched": "● 未打补丁",
        "status_unknown": "● 无法识别",
        "status_missing": "● 未找到",
        "status_error": "● 读取失败",
        "status_busy": "● 检测中…",
        "status_unknown_badge": "● 未知",
        "st_patched": "已打补丁",
        "st_unpatched": "未打补丁",
        "st_unknown": "无法识别",
        "st_missing": "未找到",
        "st_error": "读取失败",
        "detail_missing": "未找到该文件，可点“浏览…”手动指定安装位置",
        "detail_error": "读取失败：{err}",
        "detail_unknown_fallback": "未找到已知门禁签名（该版本可能改动了代码）",
        "detail_patched": "门禁命中：{detail}",
        "detail_patched_plain": "补丁已生效",
        "detail_unpatched": "门禁命中：{detail} · 点击“立即修复”写入补丁",
        "detail_unpatched_plain": "可写入补丁",
        "summary_detecting": "正在检测目标状态…",
        "summary_bad_miss": "{bad} 个无法识别 · {miss} 个未检测到",
        "summary_bad": "! {bad} 个目标无法识别 · 可复制诊断信息排查",
        "summary_todo": "● {done}/{installed} 已就绪 · {todo} 个待修复",
        "summary_miss": "已就绪 {done}/{installed} · {miss} 个组件未检测到",
        "summary_all": "✓ 全部就绪 · {total}/{total} 已打补丁",
        "summary_ok": "● {done}/{total} 已就绪",
        "busy_restore": "正在还原 {title}…",
        "busy_fix": "正在修复 {title}…",
        "busy_fix_all": "正在批量修复…",
        "busy_net": "网络自检中…",
        "log_startup": "AGY Fix 已启动，自动检测安装位置…",
        "log_startup_tip": "提示：本工具与 Google 无任何关系，仅用于学习交流；会修改底层文件，不保证不被封禁（详见“免责声明”）。",
        "log_browse_selected": "已选择 {title}: {path}",
        "log_fix_already": "{title} 已是补丁状态。",
        "log_fix_already_detail": "{title} 已是补丁状态，无需修复（{detail}）",
        "log_all_done": "所有已安装目标都已是补丁状态，无需修复。",
        "log_skip_missing": "跳过 {title}：未找到文件",
        "log_skip_unknown": "跳过 {title}：{reason}",
        "log_fix_incomplete": "{title} 修复未完成：{err}",
        "log_busy_target": "{title} 被占用：{e}",
        "log_fix_exception": "{title} 修复异常：{type}: {e}",
        "log_patch_start": "开始修复 {title}：{path}",
        "log_scan_result_warn": "{title}: {status} — {reason}",
        "log_scan_result_ok": "{title}: {status}（{detail}）",
        "log_lang_switched": "界面语言已切换为中文。",
        "err_locked_running": "{title} 正在运行，文件被占用。请先关闭它，或选择“结束进程并重试”。",
        "err_write_locked": "{title} 写入被拒绝（文件被占用）。请关闭相关程序后重试。",
        "err_no_plan": "没有可执行的写入计划",
        "err_no_byte_change": "规则匹配但未产生字节变化",
        "err_verify_failed": "写入后复核未通过：{status} {reason}",
        "err_restore_missing_file": "未找到目标文件",
        "err_no_backup": "没有备份文件（{name}），无法还原",
        "err_backup_is_patched": "备份文件本身已是补丁状态（之前被覆盖过），无法还原为原版",
        "log_backup_refreshed": "备份已过期（程序更新过），已刷新 → {name} ({size})",
        "log_backup_current": "备份已是最新 → {name}",
        "log_backup_created": "已创建备份 → {name} ({size})",
        "log_js_rule_applied": "应用规则「{rule}」：替换 {cnt} 处",
        "log_js_verify_ok": "✓ {title} 复核通过：patched · {before}… → {after}… · 替换 {applied} 处 · {n1} → {n2} 字节",
        "log_write_bytes": "写入 {n} 字节 @0x{off:x}: {old} → {new}",
        "log_bin_verify_ok": "✓ {title} 复核通过：patched · {before}… → {after}… · 写入 {written} 字节（值差异 {changed}）",
        "log_restore_start": "从备份还原 {title}：{bak} → {path}",
        "log_restore_done": "✓ 还原完成，当前状态：{status}{detail}",
        "log_restore_detail": "（{detail}）",
        "log_diag_copied": "诊断信息已复制到剪贴板。",
        "log_copy_failed": "复制失败：{e}",
        "log_open_dir_failed": "无法打开目录：{e}",
        "log_error_line": "✗ {title}：{msg}",
        "log_net_start": "开始网络自检（TLS 握手到 Google 端点，{to}s 超时）…",
        "log_net_ok_summary": "网络自检通过：Google 端点全部可达。",
        "log_net_excellent": "网络极佳（平均 {avg} ms，最高 {max} ms）：Google 端点全部高速可达，无需更换线路。",
        "log_net_good": "网络良好（平均 {avg} ms，最高 {max} ms）：Google 端点全部可达，连接较稳定。",
        "log_net_fair": "网络偏慢（平均 {avg} ms，最高 {max} ms）：基本可用但响应偏慢，如需更流畅体验可尝试切换更近节点或线路。",
        "log_net_poor": "网络较差（平均 {avg} ms，最高 {max} ms）：延迟偏高且可能不稳定，易卡顿或偶发超时，建议更换低延迟线路/节点。",
        "log_net_severe": "网络极不稳定（平均 {avg} ms，最高 {max} ms）：虽完成握手但延迟过高，实际使用极易超时或断连，强烈建议立即更换线路/节点。",
        "log_net_all_bad": "全部不可达：多半是代理/节点/防火墙问题，不是补丁问题。建议检查代理开关并更换可用线路。",
        "log_net_partial": "部分不可达（{bad}/{total}）：链路不稳定或节点丢包，建议更换更稳定的线路/节点后重试。",
        "log_net_partial_with_ms": "部分不可达（{bad}/{total}，可达端点平均 {avg} ms / 最高 {max} ms）：链路存在丢包或波动，建议更换更稳定的线路/节点后重试。",
        "net_tier_excellent": "极佳",
        "net_tier_good": "良好",
        "net_tier_fair": "偏慢",
        "net_tier_poor": "较差",
        "net_tier_severe": "极差",
        "net_tier_fail": "不可达",
        "dlg_settings_title": "设置",
        "settings_heading": "应用设置",
        "settings_lang_title": "界面语言 / Interface Language",
        "settings_lang_desc": "选择后立即生效，并保存到配置文件。安装程序中的语言选择也会同步到这里。",
        "settings_note": "配置文件：{path}",
        "settings_close": "关闭",
        "settings_current": "当前语言",
        "settings_about_title": "项目与更新",
        "settings_repo_label": "GitHub 仓库：",
        "settings_version_label": "当前版本：v{ver}",
        "settings_check_update": "检查更新",
        "settings_checking_update": "正在检查更新…",
        "settings_update_latest": "已是最新版本（v{ver}）",
        "settings_update_found": "发现新版本：v{latest}（当前 v{cur}）",
        "settings_update_fail": "检查更新失败：{err}",
        "settings_open_release": "前往下载",
        "tip_update": "仅在主动点击时通过 HTTPS 请求 GitHub Releases API 查询最新版本，不上传任何本地信息。",
        "fb_title": "遇到未知错误",
        "fb_heading": "似乎遇到了未知的错误",
        "fb_body": "AGY Fix 无法完成补丁（可能是目标程序已更新导致当前补丁方法失效）。\n是否愿意前往 GitHub 仓库提交反馈？点击“是”将在默认浏览器中打开仓库链接：\n{url}",
        "fb_detail_label": "错误详情：",
        "fb_yes": "是，前往反馈",
        "fb_no": "否",
        "fb_copy_diag": "复制诊断信息",
        "fb_copied": "已复制到剪贴板",
        "msg_restore_title": "还原备份",
        "msg_restore_no_backup": "没有可用的备份文件。",
        "msg_restore_confirm": "将用 {bak} 覆盖 {path}，\n恢复为打补丁前的原版文件。继续吗？",
        "msg_occupied_title": "文件被占用",
        "msg_occupied_retry": "{msg}\n\n是否尝试自动结束相关进程（{procs}）后重试？",
        "msg_occupied_all": "{titles} 正在运行导致文件被占用。\n是否结束相关进程（{procs}）并重试？",
        "msg_tip_title": "提示",
        "msg_diag_title": "复制诊断信息",
        "msg_diag_copied": "已将诊断信息复制到剪贴板。",
        "msg_browse_title": "选择 {title} 的可执行文件",
        "msg_browse_exe": "可执行文件",
        "msg_browse_all": "所有文件",
        "msg_startup_fail": "AGY Fix 启动失败",
        "disc_title": "AGY Fix 免责声明与使用须知",
        "disc_heading_consent": "使用前请阅读并同意核心免责声明",
        "disc_sub_consent": "以下为完整版（v2）的 8 条核心要点；勾选确认后可点“我已阅读并同意”，不同意将退出程序。",
        "disc_sub_view": "本工具与 Google、Microsoft 无任何关系，仅作学习交流。",
        "disc_agree": "我已阅读并同意",
        "disc_decline": "不同意并退出",
        "disc_view_full": "查看完整声明",
        "disc_brief_check": "我已阅读并理解上述 8 项核心要点，同意并自愿承担使用风险",
        "disc_brief_body": (
            "1. 软件性质与用途：本软件为独立开发的第三方本地文件检测、分析与兼容性调试工具，仅限个人学习、研究与兼容性排查；不提供破解、盗版分发、账号共享、付费功能解锁或代充服务。\n"
            "2. 无关联与商标声明：与 Google LLC、Alphabet Inc.、Microsoft Corporation 及相关团队无任何隶属、授权或背书关系；涉及的产品名称与商标均归各自权利人所有。\n"
            "3. 底层文件修改：点击修复后将直接修改本地可执行文件（如 language_server.exe、agy.exe）或扩展脚本（main.js、extension.js）本体；目标软件自动更新会覆盖修改。\n"
            "4. 备份与三层回滚：修改前自动创建 .agybak 备份，并支持明文 JSON 撤销日志（Undo Journal）三层回滚；若无有效备份或日志，部分目标（如 language_server.exe 主程序）无法无损逆向还原，仅能通过官方安装包或更新恢复。\n"
            "5. 服务端与封禁风险：仅修改本地分支判断，不会改变远程服务器状态、风控策略或配额；服务端仍可能限制、冻结或封禁账号，本软件不保证免于限制或封禁，且可能违反第三方服务条款。\n"
            "6. 签名失效与杀软误报：修改文件会导致数字签名失效与哈希变更；本软件自身为未签名 PyInstaller 打包产物，可能触发系统告警或杀软启发式误报，请自行核实来源与校验哈希。\n"
            "7. 离线与零遥测：默认完全离线、零遥测，不收集或上传账号、路径或日志；仅在您主动点击「网络诊断」或自配 https:// rules_url 时发起网络请求。\n"
            "8. 开源免费与免责：依据 GNU GPL-3.0 免费开源，按“现状（AS IS）”提供、无任何担保、风险自担；再分发须保留完整版权、开源许可与免责声明。"
        ),
        "disc_hint_scroll": "请向下滚动，阅读完整声明",
        "disc_hint_ready": "已滚动到底部，可以同意",
        "disc_close": "关闭",
        "diag_header": "AGY Fix v{ver} (GPL-3.0)  诊断信息  {ts}",
        "diag_not_scanned": "尚未扫描",
        "diag_net_header": "网络自检",
        "diag_footer": "[声明] 与 Google 无任何关系，仅作学习交流；会修改程序底层文件，不保证不被封禁，风险自担。",
        "target_manager_title": "Antigravity 主程序",
        "target_manager_sub": "language_server.exe · hasValidAuth 门禁",
        "target_agy_title": "Antigravity CLI",
        "target_agy_sub": "agy.exe · eligibility 门禁",
        "target_ide_title": "Antigravity IDE",
        "target_ide_sub": "main.js · isGoogleInternal 门禁",
        "target_vscode_title": "VS Code 扩展",
        "target_vscode_sub": "google.google-antigravity · 安装/更新守卫",
        "reason_missing_file": "未找到文件，可点“浏览…”手动指定",
        "detail_js_hit": "{items}",
        "js_partial_inject": "{name}（仅部分注入）",
        "detail_js_done": "{items} 已生效",
        "reason_js_no_sig": "已检测到文件，但未找到已适配的 JS 守卫签名（该版本可能改动了逻辑）",
        "reason_js_partial": "仅部分规则匹配（缺 {missing}），此版本暂未适配，拒绝写入",
        "reason_no_gate_sig": "未找到已知门禁签名（该版本可能改动了代码）",
        "detail_binary_hit": "{items}",
        "list_sep": "；",
        "gate_x64_old": "x64 旧编码 (≤2.39)",
        "gate_x64_disp32": "x64 disp32 (2.40)",
        "gate_x64_dual": "x64 双槽拷贝 (≥2.41)",
        "gate_agy_old": "x64 资格页旧形态",
        "gate_agy_inline": "x64 内联资格检查 (1.6+)",
        "rule_ide": "isGoogleInternal → true (auth)",
        "rule_vsc_guard": "安装守卫（已装则跳过下载）",
        "rule_vsc_channel": "isChannelChanged → false",
        "rule_vsc114_guard": "1.14+ 安装守卫（已装则跳过下载）",
        "rule_vsc_gen_guard": "通用安装守卫（已装且已备份则跳过下载）",
        "gate_dyn_agy": '动态: "{anchor}" 字符串 xref + nil 检查',
        "gate_dyn_manager": "动态: {anchor} 函数名锚",
        "log_dyn_gate_used": "{title}: 静态签名未命中，已由动态引擎定位门禁（{detail}）",
        "settings_rules_title": "外部规则库",
        "settings_rules_desc": "从 rules.json 加载额外的门禁签名 / JS 规则，可在不更新程序的情况下适配新版本；远程更新源可在 config.json 中设置 rules_url（或环境变量 AGYFIX_RULES_URL）。",
        "settings_rules_path": "规则文件：{path}",
        "settings_rules_loaded": "已加载 {n} 条外部规则",
        "settings_rules_none": "暂无外部规则",
        "settings_rules_check": "立即检查更新",
        "settings_rules_checking": "检查中…",
        "settings_rules_no_url": "未配置更新源（config.json 的 rules_url 或环境变量 AGYFIX_RULES_URL）",
        "log_rules_loaded": "外部规则库已加载：{n} 条生效（{path}）",
        "log_rules_bad_entry": "跳过无效规则条目 {name}：{err}",
        "log_rules_bad_json": "规则库 JSON 无效，已忽略：{err}",
        "log_rules_fetch_start": "正在检查规则库更新：{url}",
        "log_rules_updated": "✓ 规则库已更新：{n} 条生效，重新扫描…",
        "log_rules_fetch_fail": "规则库更新检查失败：{err}",
        "btn_restore_all": "全部还原",
        "busy_restore_all": "正在全部还原…",
        "log_restore_all_none": "没有可还原的备份或撤销日志。",
        "log_restore_all_done": "全部还原完成：已还原 {ok} 个，跳过/失败 {fail} 个。",
        "msg_restore_all_confirm": "确定将 {n} 个具备备份或撤销日志的目标还原到未补丁状态吗？",
        "msg_restore_confirm_undo": "未找到可用的 .agybak 备份，将使用撤销日志精确回滚 {path} 到补丁前状态，确定继续吗？",
        "msg_restore_confirm_tier3": "未找到可用备份或撤销日志，可尝试逆向移除 {path} 的补丁（写回后文件哈希可能与原版不完全一致）。确定继续吗？",
        "msg_restore_backup_stale": "备份 {bak} 大小与当前文件不一致（可能来自旧版本），已阻止直接覆盖。如确需还原请更新或重装目标程序。",
        "log_undo_saved": "已记录撤销日志：{name}",
        "log_restore_tier2": "使用撤销日志精确回滚 {title}（已校验 before/after SHA256）…",
        "log_restore_tier3": "使用逆向回滚移除 {title} 的补丁…",
        "err_tier3_unsupported": "没有可用备份或撤销日志，且此目标无法无损逆向（例如 manager 的 je 跳转字节已丢失）。请使用官方安装包/更新恢复原文件。",
        "settings_theme_title": "外观主题",
        "settings_theme_desc": "可选择浅色、深色或跟随 Windows 系统外观，切换后立即生效。",
        "theme_light": "浅色",
        "theme_dark": "深色",
        "theme_system": "跟随系统",
        "settings_rules_url_label": "远程规则源（仅支持 https://）：",
        "settings_rules_save": "保存",
        "settings_rules_open_dir": "打开目录",
        "settings_rules_saved": "已保存远程规则源",
        "settings_rules_cleared": "已清空远程规则源",
        "settings_rules_bad_url": "请输入以 https:// 开头的有效地址（留空可禁用）",
        "settings_rules_auto": "启动时自动检查规则库更新",
        "settings_scan_title": "扫描与安全策略",
        "settings_opt_auto_scan": "启动时自动扫描全部目标",
        "settings_opt_remember_win": "记住窗口大小与位置",
        "settings_opt_dynamic": "启用二进制动态门禁引擎（静态未命中时兜底）",
        "settings_opt_auto_kill": "文件被占用时直接结束相关进程并重试（慎用）",
        "settings_backup_title": "备份与回滚",
        "settings_opt_undo_journal": "打补丁时记录轻量级撤销日志（Undo Journal）",
        "settings_btn_reset_paths": "重置自定义路径",
        "settings_btn_open_cfg": "打开配置目录",
        "settings_paths_reset_ok": "已清除自定义路径并重新自动定位",
        "settings_net_title": "网络诊断",
        "settings_net_timeout": "TLS 握手超时：",
        "log_theme_switched": "外观主题已切换。",
        "log_dyn_disabled": "{title}: 动态门禁引擎已在设置中关闭，跳过动态定位。",
        "err_single_instance_note": "检测到 AGY Fix 已在运行，已切换至现有窗口。",
        "msg_restore_source_none": "没有可用的备份或撤销日志。",
        "msg_restore_confirm_all_title": "全部还原确认",
        "tip_theme": "切换界面配色：浅色、深色或跟随 Windows 应用主题。切换后会立即重建界面并保存。",
        "tip_rules": "允许在不升级程序的情况下，通过本地 rules.json 追加新的二进制门禁或 JS 匹配规则，便于快速适配目标软件更新。",
        "tip_rules_url": "填写提供 rules.json 的 https:// 地址（留空禁用远程更新）。远程文件须小于 1 MB 且通过格式校验后才会写入本地。",
        "tip_rules_auto": "开启后，每次启动软件都会在后台静默检查远程规则源是否有更新；失败时仅记录日志，不影响正常使用。",
        "tip_auto_scan": "开启后启动软件会自动并行扫描 4 类目标；关闭后可更快进入界面，需要时手动点「刷新状态」。",
        "tip_remember_win": "关闭软件时记住当前窗口尺寸和屏幕位置，下次打开自动恢复。",
        "tip_dynamic": "当静态签名因目标软件更新而全部未命中时，自动启用动态定位引擎（CLI 用字符串交叉引用，主程序用 pclntab 函数名锚）。关闭后仅允许静态签名匹配。",
        "tip_auto_kill": "修复或还原时若目标文件被占用，跳过确认弹窗直接结束相关进程并重试。建议仅在了解风险时开启，以免丢失未保存会话。",
        "tip_undo_journal": "打补丁时在配置目录额外保存轻量级撤销日志（明文 JSON，记录修改前后的 SHA256 与差异字节）。即使 .agybak 备份丢失或被覆盖，也能精确无损回滚。",
        "tip_reset_paths": "清除通过卡片「浏览…」手动指定的所有路径，恢复为自动搜索最新版本。",
        "tip_net_timeout": "设置「网络诊断」测试 4 个 Google 端点 TLS 握手时的超时秒数。校园网或高延迟代理可适当调大到 10s。",
    },
    "en": {
        "app_title": "AGY Fix — Antigravity / agy Repair Tool",
        "hero_sub": "Manager · CLI · IDE · VS Code Extension   Detect / One-click fix / Rollback",
        "footer": "AGY Fix v{ver}  ·  GPL-3.0  ·  Not affiliated with Google. For study and exchange only; modifying binaries is at your own risk",
        "btn_fix_all": "Fix All",
        "btn_refresh": "Refresh",
        "btn_net": "Network Check",
        "btn_copy_diag": "Copy Diagnostics",
        "btn_disclaimer": "Disclaimer",
        "btn_settings": "Settings",
        "btn_browse": "Browse…",
        "btn_open_dir": "Folder",
        "btn_fix_now": "Fix Now",
        "btn_restore": "Restore",
        "btn_fixed": "Fixed ✓",
        "btn_cannot_fix": "Unsupported",
        "btn_clear": "Clear",
        "log_title": "Activity Log",
        "ready": "Ready",
        "busy_default": "Working…",
        "scanning": "Scanning…",
        "detecting": "Detecting target status…",
        "path_label": "Path",
        "chip_ver_dash": "Version –",
        "chip_size_dash": "Size –",
        "chip_time_dash": "Time –",
        "chip_lock": "● File in use",
        "chip_ver": "Version v{v}",
        "chip_ver_unknown": "Version unknown",
        "chip_size": "Size {v}",
        "chip_time": "Updated {v}",
        "untitled_path": "(Not located — click \"Browse…\" to select manually)",
        "status_patched": "● Patched",
        "status_unpatched": "● Unpatched",
        "status_unknown": "● Unrecognized",
        "status_missing": "● Not Found",
        "status_error": "● Read Failed",
        "status_busy": "● Detecting…",
        "status_unknown_badge": "● Unknown",
        "st_patched": "patched",
        "st_unpatched": "unpatched",
        "st_unknown": "unrecognized",
        "st_missing": "not found",
        "st_error": "read failed",
        "detail_missing": "File not found — click \"Browse…\" to choose its location manually",
        "detail_error": "Read failed: {err}",
        "detail_unknown_fallback": "No known gate signature found (this version may have changed the code)",
        "detail_patched": "Gate matched: {detail}",
        "detail_patched_plain": "Patch is active",
        "detail_unpatched": "Gate matched: {detail} · Click \"Fix Now\" to apply the patch",
        "detail_unpatched_plain": "Ready to patch",
        "summary_detecting": "Detecting target status…",
        "summary_bad_miss": "{bad} unrecognized · {miss} not found",
        "summary_bad": "! {bad} target(s) unrecognized · copy diagnostics to investigate",
        "summary_todo": "● {done}/{installed} ready · {todo} to fix",
        "summary_miss": "{done}/{installed} ready · {miss} component(s) not found",
        "summary_all": "✓ All ready · {total}/{total} patched",
        "summary_ok": "● {done}/{total} ready",
        "busy_restore": "Restoring {title}…",
        "busy_fix": "Fixing {title}…",
        "busy_fix_all": "Fixing all targets…",
        "busy_net": "Checking network…",
        "log_startup": "AGY Fix started — detecting install locations…",
        "log_startup_tip": "Note: not affiliated with Google; for study and exchange only. Modifies underlying files; no guarantee against bans (see Disclaimer).",
        "log_browse_selected": "Selected {title}: {path}",
        "log_fix_already": "{title} is already patched.",
        "log_fix_already_detail": "{title} is already patched — no fix needed ({detail})",
        "log_all_done": "All installed targets are already patched — nothing to fix.",
        "log_skip_missing": "Skipping {title}: file not found",
        "log_skip_unknown": "Skipping {title}: {reason}",
        "log_fix_incomplete": "{title} fix incomplete: {err}",
        "log_busy_target": "{title} is in use: {e}",
        "log_fix_exception": "{title} fix error: {type}: {e}",
        "log_patch_start": "Fixing {title}: {path}",
        "log_scan_result_warn": "{title}: {status} — {reason}",
        "log_scan_result_ok": "{title}: {status} ({detail})",
        "log_lang_switched": "Interface language switched to English.",
        "err_locked_running": "{title} is running and the file is in use. Close it first, or choose \"End process and retry\".",
        "err_write_locked": "{title}: write denied (file is in use). Close the program and retry.",
        "err_no_plan": "No write plan available",
        "err_no_byte_change": "Rules matched but produced no byte changes",
        "err_verify_failed": "Post-write verification failed: {status} {reason}",
        "err_restore_missing_file": "Target file not found",
        "err_no_backup": "No backup file ({name}) — cannot restore",
        "err_backup_is_patched": "The backup itself is already patched (overwritten previously) — cannot restore the original",
        "log_backup_refreshed": "Backup was stale (program updated) — refreshed → {name} ({size})",
        "log_backup_current": "Backup is up to date → {name}",
        "log_backup_created": "Backup created → {name} ({size})",
        "log_js_rule_applied": "Applied rule \"{rule}\": {cnt} replacement(s)",
        "log_js_verify_ok": "✓ {title} verified: patched · {before}… → {after}… · {applied} replacement(s) · {n1} → {n2} bytes",
        "log_write_bytes": "Wrote {n} byte(s) @0x{off:x}: {old} → {new}",
        "log_bin_verify_ok": "✓ {title} verified: patched · {before}… → {after}… · wrote {written} byte(s) ({changed} byte value differences)",
        "log_restore_start": "Restoring {title} from backup: {bak} → {path}",
        "log_restore_done": "✓ Restore complete. Current status: {status}{detail}",
        "log_restore_detail": " ({detail})",
        "log_diag_copied": "Diagnostic info copied to clipboard.",
        "log_copy_failed": "Copy failed: {e}",
        "log_open_dir_failed": "Cannot open folder: {e}",
        "log_error_line": "✗ {title}: {msg}",
        "log_net_start": "Running network check (TLS handshake to Google endpoints, {to}s timeout)…",
        "log_net_ok_summary": "Network check passed: all Google endpoints are reachable.",
        "log_net_excellent": "Excellent network (avg {avg} ms, max {max} ms): all Google endpoints are fast and reachable.",
        "log_net_good": "Good network (avg {avg} ms, max {max} ms): all Google endpoints are reachable and stable.",
        "log_net_fair": "Fair / slow network (avg {avg} ms, max {max} ms): usable but sluggish; consider switching to a closer node or route.",
        "log_net_poor": "Poor / high latency (avg {avg} ms, max {max} ms): unstable connection that may lag or time out; switching route/node is recommended.",
        "log_net_severe": "Severely unstable network (avg {avg} ms, max {max} ms): extreme latency even though handshake finished — likely to time out in real use; switch route/node immediately.",
        "log_net_all_bad": "All endpoints unreachable: likely a proxy/node/firewall issue, not a patch issue. Check your proxy and switch to a working route.",
        "log_net_partial": "Partially unreachable ({bad}/{total}): unstable route or packet loss — switch to a more stable node/route and retry.",
        "log_net_partial_with_ms": "Partially unreachable ({bad}/{total}, reachable avg {avg} ms / max {max} ms): unstable route or packet loss — switch to a more stable node/route and retry.",
        "net_tier_excellent": "Excellent",
        "net_tier_good": "Good",
        "net_tier_fair": "Fair",
        "net_tier_poor": "Poor",
        "net_tier_severe": "Severe",
        "net_tier_fail": "Unreachable",
        "dlg_settings_title": "Settings",
        "settings_heading": "Application Settings",
        "settings_lang_title": "界面语言 / Interface Language",
        "settings_lang_desc": "Takes effect immediately and is saved to the configuration file. The language chosen in the installer is applied here as well.",
        "settings_note": "Config file: {path}",
        "settings_close": "Close",
        "settings_current": "Current language",
        "settings_about_title": "Repository & Updates",
        "settings_repo_label": "GitHub Repository:",
        "settings_version_label": "Current version: v{ver}",
        "settings_check_update": "Check for Updates",
        "settings_checking_update": "Checking for updates…",
        "settings_update_latest": "You're up to date (v{ver})",
        "settings_update_found": "New version available: v{latest} (current v{cur})",
        "settings_update_fail": "Update check failed: {err}",
        "settings_open_release": "Open Release",
        "tip_update": "Only queries GitHub Releases API over HTTPS when clicked; no local data is uploaded.",
        "fb_title": "Unexpected Error",
        "fb_heading": "An Unknown Error Occurred",
        "fb_body": "AGY Fix could not complete patching (the target app may have updated and invalidated the current patch method).\nWould you like to send feedback on the GitHub repository? Clicking \"Yes\" will open the repository link in your default browser:\n{url}",
        "fb_detail_label": "Details:",
        "fb_yes": "Yes, Report Issue",
        "fb_no": "No",
        "fb_copy_diag": "Copy Diagnostics",
        "fb_copied": "Copied to clipboard",
        "msg_restore_title": "Restore Backup",
        "msg_restore_no_backup": "No backup file is available.",
        "msg_restore_confirm": "This will overwrite {path} with {bak}\nto restore the original pre-patch file. Continue?",
        "msg_occupied_title": "File in Use",
        "msg_occupied_retry": "{msg}\n\nTry to terminate the related process(es) ({procs}) and retry?",
        "msg_occupied_all": "{titles} is/are running, locking the file(s).\nTerminate the related process(es) ({procs}) and retry?",
        "msg_tip_title": "Notice",
        "msg_diag_title": "Copy Diagnostics",
        "msg_diag_copied": "Diagnostic info has been copied to the clipboard.",
        "msg_browse_title": "Select executable for {title}",
        "msg_browse_exe": "Executable files",
        "msg_browse_all": "All files",
        "msg_startup_fail": "AGY Fix failed to start",
        "disc_title": "AGY Fix Disclaimer & Terms of Use",
        "disc_heading_consent": "Review and Accept Key Disclaimer Terms",
        "disc_sub_consent": "Summary of the 8 core points from Disclaimer v2. Check the box to agree, or decline to exit.",
        "disc_sub_view": "Not affiliated with Google or Microsoft. For study and exchange only.",
        "disc_agree": "I Have Read and Agree",
        "disc_decline": "Decline and Exit",
        "disc_view_full": "View Full Disclaimer",
        "disc_brief_check": "I have read and understood these 8 key points and assume all risks",
        "disc_brief_body": (
            "1. Nature & Purpose: An independent third-party local file inspection, analysis, and compatibility debugging tool solely for personal study, research, and troubleshooting — NOT cracking, piracy, account sharing, paid-feature unlocking, or recharge services.\n"
            "2. No Affiliation & Trademarks: Not affiliated with, authorized, or endorsed by Google LLC, Alphabet Inc., Microsoft Corporation, or their product teams. All product names and trademarks belong to their respective owners.\n"
            "3. Low-Level File Changes: Applying fixes directly modifies local executables (e.g., language_server.exe, agy.exe) or extension scripts (main.js, extension.js). Target auto-updates will overwrite these changes.\n"
            "4. Backup & 3-Tier Rollback: Automatically creates .agybak backups before writing and supports plain-JSON Undo Journal 3-tier rollback. Without a valid backup or Undo Journal, certain targets (e.g., manager / language_server.exe) cannot be losslessly reversed and must be restored via the official installer or updater.\n"
            "5. Server & Ban Risks: Alters local logic only and does NOT change remote server states, risk controls, or quotas. Servers may still restrict, suspend, or ban accounts. No guarantee against restrictions or bans; use may violate third-party Terms of Service.\n"
            "6. Signatures & Antivirus Alerts: Modified files lose digital signatures and change hashes. As an unsigned PyInstaller build, this tool itself may trigger OS warnings or heuristic antivirus false positives. Verify the source and hashes before use.\n"
            "7. Offline & Zero Telemetry: Runs offline by default with zero telemetry — no account, path, or log data is collected or uploaded. Outbound requests occur ONLY when you click \"Network Check\" or configure an https:// rules_url.\n"
            "8. Free, Open-Source & AS IS: Free and open-source under GNU GPL-3.0, provided \"AS IS\" without warranty of any kind, at your own risk. Redistribution must retain all copyright, license, and disclaimer notices."
        ),
        "disc_hint_scroll": "Scroll down to read the full notice",
        "disc_hint_ready": "Reached the bottom — you can agree now",
        "disc_close": "Close",
        "diag_header": "AGY Fix v{ver} (GPL-3.0)  Diagnostics  {ts}",
        "diag_not_scanned": "not scanned yet",
        "diag_net_header": "Network check",
        "diag_footer": "[Notice] Not affiliated with Google; for study and exchange only. Modifies underlying program files; no guarantee against bans; use at your own risk.",
        "target_manager_title": "Antigravity Manager",
        "target_manager_sub": "language_server.exe · hasValidAuth gate",
        "target_agy_title": "Antigravity CLI",
        "target_agy_sub": "agy.exe · eligibility gate",
        "target_ide_title": "Antigravity IDE",
        "target_ide_sub": "main.js · isGoogleInternal gate",
        "target_vscode_title": "VS Code Extension",
        "target_vscode_sub": "google.google-antigravity · install/update guard",
        "reason_missing_file": "File not found — click \"Browse…\" to select it manually",
        "detail_js_hit": "{items}",
        "js_partial_inject": "{name} (partially injected only)",
        "detail_js_done": "{items} active",
        "reason_js_no_sig": "File detected, but no adapted JS guard signature was found (this version may have changed its logic)",
        "reason_js_partial": "Only some rules matched (missing {missing}); this version is not adapted yet — refusing to write",
        "reason_no_gate_sig": "No known gate signature found (this version may have changed the code)",
        "detail_binary_hit": "{items}",
        "list_sep": "; ",
        "gate_x64_old": "x64 legacy encoding (≤2.39)",
        "gate_x64_disp32": "x64 disp32 (2.40)",
        "gate_x64_dual": "x64 dual-slot copy (≥2.41)",
        "gate_agy_old": "x64 legacy eligibility page",
        "gate_agy_inline": "x64 inlined eligibility check (1.6+)",
        "rule_ide": "isGoogleInternal → true (auth)",
        "rule_vsc_guard": "Install guard (skip download if installed)",
        "rule_vsc_channel": "isChannelChanged → false",
        "rule_vsc114_guard": "1.14+ install guard (skip download if installed)",
        "rule_vsc_gen_guard": "Generic install guard (skip download if installed & backed up)",
        "gate_dyn_agy": 'dynamic: "{anchor}" string xref + nil-check',
        "gate_dyn_manager": "dynamic: {anchor} function-name anchor",
        "log_dyn_gate_used": "{title}: static signatures missed — gate located by the dynamic engine ({detail})",
        "settings_rules_title": "External Rules",
        "settings_rules_desc": "Loads extra gate signatures / JS rules from rules.json so new versions can be adapted without updating the app. A remote update source can be set via rules_url in config.json (or the AGYFIX_RULES_URL environment variable).",
        "settings_rules_path": "Rules file: {path}",
        "settings_rules_loaded": "{n} external rule(s) loaded",
        "settings_rules_none": "No external rules",
        "settings_rules_check": "Check Now",
        "settings_rules_checking": "Checking…",
        "settings_rules_no_url": "No update source configured (rules_url in config.json, or the AGYFIX_RULES_URL environment variable)",
        "log_rules_loaded": "External rules loaded: {n} active ({path})",
        "log_rules_bad_entry": "Skipped invalid rules entry {name}: {err}",
        "log_rules_bad_json": "Rules JSON is invalid — ignored: {err}",
        "log_rules_fetch_start": "Checking for rules updates: {url}",
        "log_rules_updated": "✓ Rules updated: {n} active — rescanning…",
        "log_rules_fetch_fail": "Rules update check failed: {err}",
        "btn_restore_all": "Restore All",
        "busy_restore_all": "Restoring all…",
        "log_restore_all_none": "No backups or undo journals are available to restore.",
        "log_restore_all_done": "Restore all complete: {ok} restored, {fail} skipped/failed.",
        "msg_restore_all_confirm": "Restore {n} target(s) with a valid backup or undo journal back to unpatched state?",
        "msg_restore_confirm_undo": "No usable .agybak backup was found. Use the undo journal to roll {path} back to its exact pre-patch bytes?",
        "msg_restore_confirm_tier3": "No backup or undo journal was found. Attempt best-effort reverse unpatch of {path}? (Result hash may differ from the original.)",
        "msg_restore_backup_stale": "Backup {bak} size does not match the current file (likely from an older version) — blocked to prevent downgrading. Reinstall or update the target to restore.",
        "log_undo_saved": "Saved undo journal: {name}",
        "log_restore_tier2": "Rolling back {title} via undo journal (before/after SHA256 verified)…",
        "log_restore_tier3": "Reversing patch on {title} (best-effort)…",
        "err_tier3_unsupported": "No valid backup or undo journal is available, and this target cannot be losslessly reversed (e.g. manager je displacement bytes are lost). Please restore via official installer/update.",
        "settings_theme_title": "Appearance",
        "settings_theme_desc": "Choose Light, Dark, or follow your Windows system theme. Takes effect immediately.",
        "theme_light": "Light",
        "theme_dark": "Dark",
        "theme_system": "System",
        "settings_rules_url_label": "Remote rules URL (https:// only):",
        "settings_rules_save": "Save",
        "settings_rules_open_dir": "Open Folder",
        "settings_rules_saved": "Remote rules URL saved",
        "settings_rules_cleared": "Remote rules URL cleared",
        "settings_rules_bad_url": "Enter a valid URL starting with https:// (leave blank to disable)",
        "settings_rules_auto": "Automatically check for rules updates on startup",
        "settings_scan_title": "Scanning & Safety",
        "settings_opt_auto_scan": "Automatically scan all targets on startup",
        "settings_opt_remember_win": "Remember window size and position",
        "settings_opt_dynamic": "Enable binary dynamic gate engine (fallback on static miss)",
        "settings_opt_auto_kill": "Kill locking processes and retry without asking (use carefully)",
        "settings_backup_title": "Backup & Rollback",
        "settings_opt_undo_journal": "Record lightweight Undo Journal when patching",
        "settings_btn_reset_paths": "Reset Custom Paths",
        "settings_btn_open_cfg": "Open Config Folder",
        "settings_paths_reset_ok": "Custom paths cleared — re-discovering automatically",
        "settings_net_title": "Network Diagnostics",
        "settings_net_timeout": "TLS handshake timeout:",
        "log_theme_switched": "Appearance theme updated.",
        "log_dyn_disabled": "{title}: dynamic gate engine is disabled in Settings — skipping.",
        "err_single_instance_note": "AGY Fix is already running — focused the existing window.",
        "msg_restore_source_none": "No usable backup or undo journal is available.",
        "msg_restore_confirm_all_title": "Confirm Restore All",
        "tip_theme": "Switch between Light, Dark, or your Windows app theme. Applied immediately and saved to config.",
        "tip_rules": "Load extra binary gate signatures or JS rules from local rules.json to adapt to target updates without upgrading AGY Fix.",
        "tip_rules_url": "Optional https:// URL serving rules.json (leave blank to disable remote updates). Responses must be ≤1 MB and pass schema validation.",
        "tip_rules_auto": "Silently check the remote rules URL in the background on startup. Failures are logged without interrupting normal use.",
        "tip_auto_scan": "Automatically scan all 4 targets in parallel on launch. Turn off to open the UI even faster and click Refresh manually.",
        "tip_remember_win": "Save the window size and position on exit and restore it next time you launch AGY Fix.",
        "tip_dynamic": "When all static signatures miss after a target update, locate the gate dynamically (string xref for CLI, pclntab symbol anchor for Manager). Disable for strict static-only matching.",
        "tip_auto_kill": "Skip the confirmation prompt and automatically terminate locking processes to retry patching or restoring. Use with caution to avoid losing unsaved work.",
        "tip_undo_journal": "Record a lightweight plain-JSON undo journal (before/after SHA256 and changed bytes/text) when patching, enabling exact lossless rollback even if .agybak is missing or overwritten.",
        "tip_reset_paths": "Clear all manually selected paths from Browse… and return to automatic discovery.",
        "tip_net_timeout": "TLS handshake timeout in seconds for the 4 Google endpoints in Network Check. Increase to 10s on high-latency links.",
    },
}


def set_language(lang: str) -> None:
    """切换当前界面语言（zh / en），未知值回退到 zh。"""
    global LANG
    LANG = lang if lang in SUPPORTED_LANGS else "zh"


def tr(key: str, **kw) -> str:
    table = STRINGS.get(LANG) or STRINGS["zh"]
    s = table.get(key)
    if s is None:
        s = STRINGS["zh"].get(key, key)
    if kw:
        try:
            s = s.format(**kw)
        except Exception:
            pass
    return s


def disclaimer_text() -> str:
    return DISCLAIMER_TEXT_EN if LANG == "en" else DISCLAIMER_TEXT_ZH


def _lang_from_registry() -> str:
    """读取安装程序写入的语言（HKCU\\Software\\AGYFix\\Language）。"""
    if os.name != "nt":
        return ""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\AGYFix") as key:
            v, _ = winreg.QueryValueEx(key, "Language")
            v = str(v or "").strip().lower()
            if v in ("zh", "chinesesimplified", "chinese"):
                return "zh"
            if v in ("en", "english"):
                return "en"
    except Exception:
        pass
    return ""


def detect_initial_language(cfg: Optional[dict] = None) -> str:
    """语言优先级：环境变量 AGYFIX_LANG > 配置 lang > 安装程序注册表 > 默认 zh。"""
    env = (os.environ.get("AGYFIX_LANG") or "").strip().lower()
    if env in SUPPORTED_LANGS:
        return env
    if cfg is None:
        cfg = load_config()
    v = str(cfg.get("lang") or "").strip().lower()
    if v in SUPPORTED_LANGS:
        return v
    reg = _lang_from_registry()
    if reg:
        return reg
    return "zh"

# ---------------------------------------------------------------------------
# 门禁定义（字节级签名）
# ---------------------------------------------------------------------------
# 每个 Gate 表示“某个版本里同一逻辑门禁被编译成的一种形态”：
#   sig      : 未打补丁时的字节正则
#   patched  : 已打补丁后的字节正则
#   fix      : 要写入的字节
#   offset   : 写入位置相对匹配起点的偏移


@dataclass(frozen=True)
class Gate:
    name: str
    sig: "re.Pattern[bytes]"
    patched: "re.Pattern[bytes]"
    fix: bytes
    offset: int


def _gate(name: str, sig: bytes, patched: bytes, fix: bytes, offset: int = 0) -> Gate:
    return Gate(
        name=name,
        sig=re.compile(sig, re.S),
        patched=re.compile(patched, re.S),
        fix=fix,
        offset=offset,
    )


# --- language_server.exe (Antigravity 后端) 的 hasValidAuth 门禁 ------------
MANAGER_GATES: List[Gate] = [
    _gate(
        "x64 旧编码 (≤2.39)",
        rb"\x80\x78\x08\x00\x74.\x48\x8b.\x24.\x48\x89.\x60",
        rb"\xc6\x40\x08\x01\x90\x90\x48\x8b.\x24.\x48\x89.\x60",
        b"\xc6\x40\x08\x01\x90\x90",
    ),
    _gate(
        "x64 disp32 (2.40)",
        rb"\x80\x78\x08\x00\x74.\x48\x8b\x94\x24\x90\x00\x00\x00\x48\x89\x50\x60",
        rb"\xc6\x40\x08\x01\x90\x90\x48\x8b\x94\x24\x90\x00\x00\x00\x48\x89\x50\x60",
        b"\xc6\x40\x08\x01\x90\x90",
    ),
    _gate(
        "x64 双槽拷贝 (≥2.41)",
        rb"\x80\x78\x08\x00\x74.\x48\x8b\x94\x24\x88\x00\x00\x00\x48\x89\x50\x60"
        rb"\x48\x8b\x94\x24\x90\x00\x00\x00\x48\x89\x50\x68",
        rb"\xc6\x40\x08\x01\x90\x90\x48\x8b\x94\x24\x88\x00\x00\x00\x48\x89\x50\x60"
        rb"\x48\x8b\x94\x24\x90\x00\x00\x00\x48\x89\x50\x68",
        b"\xc6\x40\x08\x01\x90\x90",
    ),
]

# --- agy.exe (Antigravity CLI) 的 eligibility 门禁 -------------------------
AGY_GATES: List[Gate] = [
    _gate(
        "x64 资格页旧形态",
        rb"\x48\x85\xc0\x0f\x84....\x80\x78\x08\x00\x0f\x85....",
        rb"\x48\x85\xc0\x0f\x84....\x48\x85\xc0\x90\x0f\x85....",
        b"\x48\x85\xc0\x90",
        9,
    ),
    _gate(
        "x64 内联资格检查 (1.6+)",
        rb"\x48\x85\xc9\x0f\x84....\x80\x79\x08\x00\x0f\x85....\x48\x89\xc8",
        rb"\x48\x85\xc9\x0f\x84....\x48\x85\xc9\x90\x0f\x85....\x48\x89\xc8",
        b"\x48\x85\xc9\x90",
        9,
    ),
]


@dataclass(frozen=True)
class JsRule:
    """JS 文本补丁规则：pat 命中则替换为 repl，done 表示已打过。

    repl 既可以是 bytes（正则替换模板，支持 \\g<0> 等组引用），也可以是
    callable(match) -> bytes（re.sub 原生支持，用于按 match.string 上下文现场
    推导替换文本，见 VSCODE_JS_RULES_GENERIC）。
    """

    name: str
    pat: "re.Pattern[bytes]"
    done: "re.Pattern[bytes]"
    repl: Union[bytes, Callable]
    keep_anchor: bool = False  # 注入式规则：替换后原锚点仍保留（以 done 标记判定已打）


# --- Antigravity IDE (resources/app/out/main.js): isGoogleInternal -> true ----
IDE_JS_RULES: List[JsRule] = [
    JsRule(
        "isGoogleInternal → true (auth)",
        re.compile(rb"(resetIsTierGCPTos\(\),)this\.(?:[A-Za-z_$0-9]+\.)+isGoogleInternal"),
        re.compile(rb"resetIsTierGCPTos\(\),true"),
        rb"\g<1>true",
    ),
]

# --- VS Code 扩展 google.google-antigravity (extension.js) -------------------
# 与上游 Open AG Patcher 相同的两处 JS 守卫（旧版扩展形态）：
#   Part1: 已有二进制则跳过版本检查/重新下载
#   Part2: 渠道变更判定强制为 false
_VSC_INJECT = (
    b"{const __primary=options.targetPathOverride||getInstalledTargetPath();"
    b"const __candidates=[__primary,"
    b"(0,path_1.join)((0,path_1.dirname)(__primary),'antigravity'+((0,path_1.extname)(__primary)||''))];"
    b"for(const __p of __candidates){if(__p&&await pathExists(__p)){"
    b"outputChannel.appendLine('[INSTALL] Existing binary found at '+__p+'. "
    b"Skipping version check and re-download.');return __p;}}}"
)
VSCODE_JS_RULES: List[JsRule] = [
    JsRule(
        "安装守卫（已装则跳过下载）",
        re.compile(
            rb"(outputChannel\s*\.\s*appendLine\s*\(\s*(['\"])\[INSTALL\]\s*Checking Antigravity releases[^'\"]*\2\s*\)\s*;?)"
        ),
        re.compile(rb"\[INSTALL\] Existing binary found at "),
        rb"\g<1>" + _VSC_INJECT,
        keep_anchor=True,
    ),
    JsRule(
        "isChannelChanged → false",
        re.compile(
            rb"const\s+isChannelChanged\s*=\s*manifestFetched\s*&&\s*lastInstalledUrl\s*!==\s*releaseBaseUrl\s*;"
        ),
        re.compile(rb"const\s+isChannelChanged\s*=\s*false\s*;"),
        b"const isChannelChanged = false;",
    ),
]

# --- VS Code 扩展 1.14+ (extension.js 安装流程重写) -------------------------
# 1.14.0 中旧的 appendLine 锚点与 isChannelChanged 赋值已被改写；主安装函数 ud
# 取到安装路径 ha 后注入早期返回守卫：只要目标二进制已存在，就跳过版本检查与
# 重新下载，避免扩展把已打补丁的 agy.exe 覆盖掉。
_VSC_114_ANCHOR = rb"let ha=t!=null\?t:Ac\(\),ta=\(0,pa\.dirname\)\(ha\);"
_VSC_114_INJECT = (
    b'if((0,na.existsSync)(ha)){m.appendLine("[INSTALL] Existing binary found at "+ha+". '
    b'Skipping version check and re-download.");return ha}'
)
VSCODE_JS_RULES_114: List[JsRule] = [
    JsRule(
        "1.14+ 安装守卫（已装则跳过下载）",
        re.compile(_VSC_114_ANCHOR),
        re.compile(rb"\[INSTALL\] Existing binary found at "),
        rb"\g<0>" + _VSC_114_INJECT,
        keep_anchor=True,
    ),
]

# --- VS Code 扩展通用形态（1.14 字面锚点之后的新版本兜底） -------------------
# 不依赖压缩后的具体标识符名：锚定 “let p=a!=null?a:b(),d=(0,c.dirname)(p);” 的
# 通用形态（1.14 实测唯一命中，标识符 ha/t/Ac/pa 仅为该版示例）。三重上下文验证
# 把误匹配概率压到可忽略（借鉴上游 v1.4.x modern 路径）：
#   ① 整文件含 "targetPathOverride:"（1.14 实测在锚点前 ~750 字节，故用 \A 前瞻）
#   ② 整文件含 "[INSTALL] Initializing update check."（实测在锚点后 ~430 字节）
#   ③ 锚点后 8000 字节内出现 "[INSTALL] Checking Antigravity releases"（+7001）
# 注入守卫为双条件（借鉴上游）：二进制与 .agybak 副本同时存在才跳过下载 —— 只
# 保护“已打过补丁”的安装，全新安装仍正常下载。done 标记取注入自带的 ".agybak"
# 守卫特征（与 1.14 字面规则的单条件注入互不干扰，两者可各自判定已打状态）。
_VSC_GENERIC_PAT = (
    rb"(?s)\A"
    rb"(?=[\s\S]*?targetPathOverride:)"
    rb"(?=[\s\S]*?\[INSTALL\] Initializing update check\.)"
    rb"[\s\S]*?"
    rb"let (?P<p>\w+)=(?P<a>\w+)!=null\?(?P=a):(?P<b>\w+)\(\),"
    rb"(?P<d>\w+)=\(0,(?P<c>\w+)\.dirname\)\((?P=p)\);"
    rb"(?=(?:.{0,8000}?)\[INSTALL\]\s*Checking Antigravity releases)"
)
_VSC_EXISTS_SYNC_RX = re.compile(rb"\(0,(\w+)\.existsSync\)")


def _vsc_generic_repl(m) -> bytes:
    """按锚点上下文现场推导注入文本（repl 传函数时 re.sub 原生支持）。"""
    data = m.string
    # 上下文验证（正常不会走到这里：pat 已含同样检查，此处兜底防误用）
    if b"targetPathOverride:" not in data or b"[INSTALL] Initializing update check." not in data:
        return m.group(0)
    p = m.group("p")
    fs = None
    # 注意：pat 以 \A 锚定整文件，m.start() 为 0；取锚点标识符的位置才对
    seen = _VSC_EXISTS_SYNC_RX.findall(data[: m.start("p")])
    if seen:
        fs = seen[-1]  # 锚点前最后一个 (0,X.existsSync) 使用的命名空间
    elif b"na.existsSync" in data:
        fs = b"na"  # 回退：仅当文件中确实存在 na 命名空间时才使用
    if not p or fs is None:
        return m.group(0)  # 推导不出可用的命名空间：拒绝注入（保持原样）
    return (
        m.group(0)
        + b"if((0,"
        + fs
        + b".existsSync)("
        + p
        + b")&&(0,"
        + fs
        + b".existsSync)("
        + p
        + b'+".agybak")){return '
        + p
        + b"}"
    )


VSCODE_JS_RULES_GENERIC: List[JsRule] = [
    JsRule(
        "通用安装守卫（已装且已备份则跳过下载）",
        re.compile(_VSC_GENERIC_PAT, re.S),
        re.compile(rb'\+"\.agybak"\)\)\{return \w+\}'),
        _vsc_generic_repl,
        keep_anchor=True,
    ),
]
# 按版本形态分组的备选规则集：同一时刻只采用“能命中签名”的那一组（先者优先）
VSCODE_JS_RULE_SETS: List[List[JsRule]] = [
    VSCODE_JS_RULES,
    VSCODE_JS_RULES_114,
    VSCODE_JS_RULES_GENERIC,
]

_GATE_NAME_KEYS = {
    "x64 旧编码 (≤2.39)": "gate_x64_old",
    "x64 disp32 (2.40)": "gate_x64_disp32",
    "x64 双槽拷贝 (≥2.41)": "gate_x64_dual",
    "x64 资格页旧形态": "gate_agy_old",
    "x64 内联资格检查 (1.6+)": "gate_agy_inline",
}
_RULE_NAME_KEYS = {
    "isGoogleInternal → true (auth)": "rule_ide",
    "安装守卫（已装则跳过下载）": "rule_vsc_guard",
    "isChannelChanged → false": "rule_vsc_channel",
    "1.14+ 安装守卫（已装则跳过下载）": "rule_vsc114_guard",
    "通用安装守卫（已装且已备份则跳过下载）": "rule_vsc_gen_guard",
}


def gate_label(name: str) -> str:
    k = _GATE_NAME_KEYS.get(name)
    return tr(k) if k else name


def rule_label(name: str) -> str:
    k = _RULE_NAME_KEYS.get(name)
    return tr(k) if k else name


# ---------------------------------------------------------------------------
# 二进制动态门禁引擎（静态签名全部未命中时启用）
# ---------------------------------------------------------------------------
# 不再依赖“某版本编译产物的固定字节串”，而是从跨版本稳定的锚点出发，在小窗口内
# 现场识别门禁指令并推导补丁字节（方法原型见 docs/research/goprobe_dynamic.py）：
#   agy     —— 错误字符串 "Account ineligible" 的 lea rip 交叉引用为锚（1.5.22 /
#           1.6.1 实测均恰好 1 处字符串 + 1 处引用）；引用点前 768 字节窗口内扫
#           cmp byte [reg+8], imm8 + jcc 候选，约束：imm==0、rm 非 SIB/disp32 形、
#           前置 24 字节内有 test reg,reg（nil 检查）、jcc 为 rel32 且跳转目标越过
#           lea（跳过错误构造块）。fix = test reg,reg + nop 填满 cmp 长度，jcc 原样
#           保留 —— 与静态补丁（48 85 xx 90）形态完全一致。
#   manager —— pclntab 函数名锚（链条式回退：ValidateAndOnboardAccount（2.42 实测
#           门禁所在）→ PersonalAuthValidator).Validate（上游 QNIX 验证过的旧版锚）
#           → authclient 家族全体）；函数 span（限 64KB）内扫同样候选，约束：
#           imm==0、+40 字节内存在 token store（48 89 mod01 60/68）。fix =
#           mov byte [reg+8],1 + nop 填满 jcc —— 与静态补丁形态一致。
# 产出的伪 Gate（sig/patched 为现场字节的精确 escape）完全复用现有
# plan → patch_target → 写后复核 管道；任何一步失败都返回 None，分析保持
# unknown（“未知即拒绝写入”的哲学不变）。仅用 struct/re/bisect，非 PE / 非 Go
# 二进制直接抛异常或返回空，不产生任何写入。

_DYN_LEA_RX = re.compile(rb"[\x48\x4c\x4d]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]", re.S)
_DYN_CAND_RX = re.compile(rb"\x41?\x80[\x78-\x7f]\x08", re.S)
_DYN_NIL_RX = re.compile(rb"[\x48\x4c]\x85[\xc0-\xff]")
_DYN_TOKEN_RX = re.compile(rb"\x48\x89[\x40-\x7f][\x60\x68]")
_DYN_AGY_PATCHED_RX = re.compile(rb"[\x48\x4d]\x85[\xc0-\xff]\x90{1,2}\x0f[\x84\x85]....", re.S)
_DYN_MGR_PATCHED_RX = re.compile(rb"(?:\x41)?\xc6[\x40-\x4f]\x08\x01\x90{1,6}.{0,29}\x48\x89[\x40-\x7f][\x60\x68]", re.S)
_DYN_NEVER_RX = re.compile(rb"(?!)")  # 永不匹配：marker 型伪 Gate 的占位 sig
_DYN_PCLN_MAGICS = (0xF1, 0xF0, 0xFA, 0xFB)  # Go 1.20+ / 1.18 / 1.16 / 1.2-1.15
_DYN_MGR_ANCHORS = (
    r"authclient\.ValidateAndOnboardAccount$",
    r"PersonalAuthValidator\)\.Validate$",
    r"authclient\.",
)
_DYN_PCLN_CACHE: dict = {}  # (path, size, mtime) -> [(va, name)]，只保留最近一条


def pe_sections(data: bytes) -> List[Tuple[str, int, int, int, int, int]]:
    """解析 PE 节表 → [(name, va, vsize, rawptr, rawsize, chars)]；非 PE 抛异常。"""
    if len(data) < 0x40:
        raise ValueError("file too small for PE")
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e_lfanew : e_lfanew + 4] != b"PE\0\0":
        raise ValueError("not a PE file")
    coff = e_lfanew + 4
    nsec = struct.unpack_from("<H", data, coff + 2)[0]
    opt_size = struct.unpack_from("<H", data, coff + 16)[0]
    sec = coff + 20 + opt_size
    out: List[Tuple[str, int, int, int, int, int]] = []
    for i in range(nsec):
        s = sec + 40 * i
        if s + 40 > len(data):
            raise ValueError("truncated section table")
        name = data[s : s + 8].rstrip(b"\0").decode("latin1")
        vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, s + 8)
        chars = struct.unpack_from("<I", data, s + 36)[0]
        out.append((name, va, vsize, rawptr, rawsize, chars))
    return out


def _va_mapper(secs):
    """返回 (off_to_va, va_to_off)：PE 节表的文件偏移 ↔ 虚拟地址双向映射。"""

    def off_to_va(off: Optional[int]) -> Optional[int]:
        if off is None:
            return None
        for _n, sva, _vs, rawptr, rawsize, _c in secs:
            if rawptr <= off < rawptr + rawsize:
                return sva + (off - rawptr)
        return None

    def va_to_off(va: Optional[int]) -> Optional[int]:
        if va is None:
            return None
        for _n, sva, vsize, rawptr, rawsize, _c in secs:
            if sva <= va < sva + max(vsize, rawsize):
                return rawptr + (va - sva)
        return None

    return off_to_va, va_to_off


def _gate_candidates(data: bytes, lo: int, hi: int) -> List[Tuple[int, int, bool, int, int, int]]:
    """[lo, hi) 内扫描 cmp byte [reg+8], imm8 + jcc 门禁候选。

    返回 (off, rm, has_rex, imm, jop, jlen)：off 指向 0x80 操作码（可选 REX.B
    前缀位于 off-1）、rm 为 modrm 的 rm 字段、jop/jlen 为紧随其后的条件跳转
    （rel8=2 字节 / 0F 8x rel32=6 字节），无 jcc 的 cmp 不算候选。
    """
    out: List[Tuple[int, int, bool, int, int, int]] = []
    for m in _DYN_CAND_RX.finditer(data, lo, hi):
        i = m.start()
        has_rex = data[i] == 0x41
        if has_rex:
            i += 1
        j = i + 4
        if j >= hi or j + 6 > len(data):
            continue
        op = data[j]
        if op == 0x0F and 0x80 <= data[j + 1] <= 0x8F:
            jop, jlen = data[j + 1], 6
        elif 0x70 <= op <= 0x7F:
            jop, jlen = op, 2
        else:
            continue
        out.append((i, data[i + 1] & 7, has_rex, data[i + 3], jop, jlen))
    return out


def _dyn_lea_refs(data: bytes, secs, str_va: int) -> List[int]:
    """可执行段内所有 lea reg,[rip+disp32] 且解析到 str_va 的位置（文件偏移）。"""
    out: List[int] = []
    for _n, sva, _vs, rawptr, rawsize, chars in secs:
        if not (chars & 0x20000000):  # IMAGE_SCN_MEM_EXECUTE
            continue
        end = min(rawptr + rawsize, len(data))
        if end <= rawptr:
            continue
        # 命中条件 site_va + 7 + disp == str_va 等价于 i + disp == want
        want = str_va - 7 - sva + rawptr
        for m in _DYN_LEA_RX.finditer(data, rawptr, end):
            i = m.start()
            if i + 7 > len(data):
                continue
            disp = struct.unpack_from("<i", data, i + 3)[0]
            if i + disp == want:
                out.append(i)
    return out


def _dyn_agy_gates_in_window(data: bytes, lea_off: int, lea_va: int, off_to_va, anchor: str) -> List[Gate]:
    """lea 引用点前的窗口内推导 agy 伪 Gate（未打补丁候选 + 已打补丁标记）。"""
    gates: List[Gate] = []
    name = tr("gate_dyn_agy", anchor=anchor)
    lo, hi = max(0, lea_off - 768), lea_off
    for off, rm, has_rex, imm, jop, jlen in _gate_candidates(data, lo, hi):
        if imm != 0 or rm in (4, 5) or jlen != 6:
            continue  # 资格标志位与 0 比较；rm 4/5 不是 [reg+disp8]；跳转须 rel32
        if not _DYN_NIL_RX.search(data, max(0, off - 24), off):
            continue  # 前置 24 字节内应有 test reg,reg（对象 nil 检查）
        jcc_off = off + 4
        jcc_va = off_to_va(jcc_off)
        rel = struct.unpack_from("<i", data, jcc_off + 2)[0]
        if jcc_va is None or jcc_va + 6 + rel <= lea_va:
            continue  # 跳转目标必须越过 lea（跳过错误构造块）
        write_off = off - (1 if has_rex else 0)
        cmp_len = 5 if has_rex else 4
        modrm = 0xC0 | rm | (rm << 3)
        if has_rex:  # REX.W+R+B：test r(8+rm),r(8+rm)
            fix = bytes((0x4D, 0x85, modrm)) + b"\x90\x90"
        else:  # REX.W：test rm,rm
            fix = bytes((0x48, 0x85, modrm)) + b"\x90"
        region = data[write_off : write_off + cmp_len + jlen]
        patched = fix + data[jcc_off : jcc_off + jlen]
        gates.append(
            Gate(
                name=name,
                sig=re.compile(re.escape(region), re.S),
                patched=re.compile(re.escape(patched), re.S),
                fix=fix,
                offset=0,
            )
        )
    # 已打补丁形态（我们或 QNIX 风格的 test+90+jcc）：反推原始 cmp 重建伪 Gate
    for m in _DYN_AGY_PATCHED_RX.finditer(data, lo, hi):
        p = m.start()
        rex, modrm = data[p], data[p + 2]
        nops = 1
        while data[p + 3 + nops] == 0x90:
            nops += 1
        if (rex == 0x4D) != (nops == 2):
            continue  # 与“REX.B 对应 5 字节区域 / 无 REX 对应 4 字节”形态不符
        jcc_off = p + 3 + nops
        rel = struct.unpack_from("<i", data, jcc_off + 2)[0]
        jcc_va = off_to_va(jcc_off)
        if jcc_va is None or jcc_va + 6 + rel <= lea_va:
            continue
        rm = modrm & 7
        orig = (b"\x41" if rex == 0x4D else b"") + bytes((0x80, 0x78 | rm, 0x08, 0x00)) + data[jcc_off : jcc_off + 6]
        fix = bytes((rex, 0x85, modrm)) + b"\x90" * nops
        gates.append(
            Gate(
                name=name,
                sig=_DYN_NEVER_RX,  # 只用于已打补丁检测，不参与写入计划
                patched=re.compile(re.escape(m.group(0)), re.S),
                fix=fix,
                offset=0,
            )
        )
    return gates


def _dyn_locate_agy(data: bytes, secs, off_to_va) -> Optional[List[Gate]]:
    """agy.exe：字符串 xref 锚定 → 窗口扫描 → 伪 Gate 列表；失败返回 None。"""
    for lit in (b"Account ineligible", b"Unable to verify account eligibility"):
        anchor = lit.decode("latin1")
        str_offs: List[int] = []
        start = 0
        while len(str_offs) < 8:  # 防御：异常多的重复字符串只取前几处
            i = data.find(lit, start)
            if i < 0:
                break
            str_offs.append(i)
            start = i + 1
        gates: List[Gate] = []
        for so in str_offs:
            str_va = off_to_va(so)
            if str_va is None:
                continue
            for lea_off in _dyn_lea_refs(data, secs, str_va):
                lea_va = off_to_va(lea_off)
                if lea_va is None:
                    continue
                gates += _dyn_agy_gates_in_window(data, lea_off, lea_va, off_to_va, anchor)
        if gates:
            seen = set()
            out: List[Gate] = []
            for g in gates:
                key = (g.sig.pattern, g.patched.pattern, g.fix)
                if key not in seen:
                    seen.add(key)
                    out.append(g)
            return out
    return None


def _find_pclntab(data: bytes) -> Optional[int]:
    """定位 Go pclntab（magic 小端 u32 + 头部合法性校验）；找不到返回 None。"""
    for m in _DYN_PCLN_MAGICS:
        magic = struct.pack("<I", 0xFFFFFFF0 | (m & 0xF))
        start = 0
        while True:
            i = data.find(magic, start)
            if i < 0:
                break
            start = i + 1
            if i + 16 > len(data):
                continue
            if data[i + 4] == 0 and data[i + 5] == 0 and data[i + 6] in (1, 2, 4) and data[i + 7] in (4, 8):
                nfunc = struct.unpack_from("<Q" if data[i + 7] == 8 else "<I", data, i + 8)[0]
                if 100 < nfunc < 5_000_000:
                    return i
    return None


def _parse_pclntab_funcs(data: bytes, base: int) -> List[Tuple[int, str]]:
    """解析 pclntab → 排序的 [(va, name)]；结构异常时返回尽力解析的结果。"""
    ptr = data[base + 7]
    U = "<Q" if ptr == 8 else "<I"
    o = base + 8
    vals = [struct.unpack_from(U, data, o + k * ptr)[0] for k in range(8)]
    nfunc, _nfiles, text_start, funcname_off, _cu, _filetab, _pctab, pcln_off = vals
    ft = base + pcln_off
    out: List[Tuple[int, str]] = []
    for i in range(nfunc):
        if ft + 8 * i + 8 > len(data):
            break
        entryoff, funcoff = struct.unpack_from("<II", data, ft + 8 * i)
        noff = ft + funcoff + 4
        if noff + 4 > len(data):
            continue
        nameoff = struct.unpack_from("<i", data, noff)[0]
        s = base + funcname_off + nameoff
        if not (0 <= s < len(data)):
            continue
        e = data.find(b"\0", s)
        if e < 0:
            continue
        out.append((text_start + entryoff, data[s:e].decode("utf-8", "replace")))
    return out


def _go_functions_cached(a: "Analysis", data: bytes) -> List[Tuple[int, str]]:
    """pclntab 函数名表（按 path/size/mtime 缓存最近一次，避免重复解析大文件）。"""
    key = (a.path, a.size, a.mtime)
    cached = _DYN_PCLN_CACHE.get(key)
    if cached is not None:
        return cached
    funcs: List[Tuple[int, str]] = []
    base = _find_pclntab(data)
    if base is not None:
        funcs = _parse_pclntab_funcs(data, base)
    if funcs:
        _DYN_PCLN_CACHE.clear()
        _DYN_PCLN_CACHE[key] = funcs
    return funcs


def _dyn_mgr_gates_in_span(data: bytes, lo: int, hi: int, anchor: str) -> List[Gate]:
    """函数 span 内推导 manager 伪 Gate（未打补丁候选 + 已打补丁标记）。"""
    gates: List[Gate] = []
    name = tr("gate_dyn_manager", anchor=anchor)
    for off, rm, has_rex, imm, jop, jlen in _gate_candidates(data, lo, hi):
        if imm != 0:
            continue  # hasValidAuth 标志位与 0 比较
        ts = _DYN_TOKEN_RX.search(data, off, off + 40)
        if not ts:
            continue  # 门禁后 +40 内须有 token store（mod01 disp 60/68）
        write_off = off - (1 if has_rex else 0)
        cmp_len = 5 if has_rex else 4
        fix = (b"\x41" if has_rex else b"") + bytes((0xC6, 0x40 | rm, 0x08, 0x01)) + b"\x90" * jlen
        region = data[write_off : write_off + cmp_len + jlen]
        # 已打补丁形态预测：fix + 其后直到 token store 结束的原字节（与静态 patched 签名同构）
        patched = fix + data[write_off + cmp_len + jlen : ts.end()]
        gates.append(
            Gate(
                name=name,
                sig=re.compile(re.escape(region), re.S),
                patched=re.compile(re.escape(patched), re.S),
                fix=fix,
                offset=0,
            )
        )
    for m in _DYN_MGR_PATCHED_RX.finditer(data, lo, hi):
        p = m.start()
        has_rex = data[p] == 0x41
        b0 = p + 1 if has_rex else p  # c6 操作码位置
        modrm = data[b0 + 1]
        nops = 0
        while data[b0 + 4 + nops] == 0x90:
            nops += 1
        rm = modrm & 7
        fix = (b"\x41" if has_rex else b"") + bytes((0xC6, 0x40 | rm, 0x08, 0x01)) + b"\x90" * nops
        gates.append(
            Gate(
                name=name,
                sig=_DYN_NEVER_RX,  # 只用于已打补丁检测，不参与写入计划
                patched=re.compile(re.escape(m.group(0)), re.S),
                fix=fix,
                offset=0,
            )
        )
    return gates


def _dyn_locate_manager(a: "Analysis", data: bytes, secs, va_to_off) -> Optional[List[Gate]]:
    """language_server.exe：pclntab 函数名锚定 → span 扫描 → 伪 Gate；失败 None。"""
    funcs = _go_functions_cached(a, data)
    if not funcs:
        return None
    entries = [va for va, _n in funcs]
    for pat in _DYN_MGR_ANCHORS:
        rx = re.compile(pat)
        matched = [(va, n) for va, n in funcs if rx.search(n)]
        if not matched:
            continue
        gates: List[Gate] = []
        for entry_va, fn in matched:
            i = bisect.bisect_right(entries, entry_va) - 1
            end_va = entries[i + 1] if i + 1 < len(entries) else entry_va + 0x10000
            span = min(end_va - entry_va, 64 * 1024)
            lo, hi = va_to_off(entry_va), va_to_off(entry_va + span)
            if lo is None or hi is None or hi <= lo:
                continue
            gates += _dyn_mgr_gates_in_span(data, lo, hi, fn.rsplit(".", 1)[-1])
        if gates:
            seen = set()
            out: List[Gate] = []
            for g in gates:
                key = (g.sig.pattern, g.patched.pattern)
                if key not in seen:
                    seen.add(key)
                    out.append(g)
            return out
    return None


def dynamic_analyze_binary(a: "Analysis", data: bytes) -> Optional[List[Gate]]:
    """静态签名全部未命中时的动态门禁定位（只读 data；写入仍由 patch_target 完成）。

    返回可直接交给静态扫描循环的伪 Gate 列表（manager/agy 二进制目标专用）；
    非 PE / 非 Go / 锚点失效等任何失败都返回 None，分析保持 unknown。
    """
    t = a.target
    if t.kind not in ("manager", "agy"):
        return None
    try:
        secs = pe_sections(data)
        off_to_va, va_to_off = _va_mapper(secs)
        if t.kind == "agy":
            return _dyn_locate_agy(data, secs, off_to_va)
        return _dyn_locate_manager(a, data, secs, va_to_off)
    except Exception:
        return None


def target_title(t: "Target") -> str:
    return tr(f"target_{t.key}_title")


def target_subtitle(t: "Target") -> str:
    return tr(f"target_{t.key}_sub")


@dataclass
class Target:
    key: str
    title: str
    subtitle: str
    gates: List[Gate]
    candidates: List[str]
    proc_names: List[str]
    backup_ext: str = ".agybak"
    version_file: Optional[str] = None
    kind: str = "generic"  # manager / agy（二进制）；ide / vscode（JS 文本）
    js_rules: List[JsRule] = field(default_factory=list)
    js_rule_sets: List[List[JsRule]] = field(default_factory=list)  # 可选的按版本分组的规则集


def _default_targets() -> List[Target]:
    programs = os.path.join(LOCALAPPDATA, "Programs")
    manager_candidates = [
        os.path.join(programs, r"antigravity\resources\bin\language_server.exe"),
        os.path.join(programs, r"Antigravity IDE\resources\bin\language_server.exe"),
    ]
    agy_candidates = [
        os.path.join(HOME, r".gemini\bin\agy.exe"),
        os.path.join(programs, r"agy\agy.exe"),
    ]
    ide_candidates = [
        os.path.join(programs, r"Antigravity IDE\resources\app\out\main.js"),
        os.path.join(programs, r"Antigravity IDE\resources\app\main.js"),
    ]
    vscode_candidates = []
    return [
        Target(
            key="manager",
            title="Antigravity 主程序",
            subtitle="language_server.exe · hasValidAuth 门禁",
            gates=MANAGER_GATES,
            candidates=[p for p in manager_candidates if p],
            proc_names=["Antigravity.exe", "language_server.exe"],
            kind="manager",
        ),
        Target(
            key="agy",
            title="Antigravity CLI",
            subtitle="agy.exe · eligibility 门禁",
            gates=AGY_GATES,
            candidates=[p for p in agy_candidates if p],
            proc_names=["agy.exe"],
            version_file=".gemini\\bin\\agy.version.json",
            kind="agy",
        ),
        Target(
            key="ide",
            title="Antigravity IDE",
            subtitle="main.js · isGoogleInternal 门禁",
            gates=[],
            candidates=[p for p in ide_candidates if p],
            proc_names=["Antigravity.exe", "Antigravity IDE.exe"],
            kind="ide",
            js_rules=IDE_JS_RULES,
        ),
        Target(
            key="vscode",
            title="VS Code 扩展",
            subtitle="google.google-antigravity · 安装/更新守卫",
            gates=[],
            candidates=vscode_candidates,
            proc_names=["Code.exe"],
            kind="vscode",
            js_rules=VSCODE_JS_RULES,
            js_rule_sets=VSCODE_JS_RULE_SETS,
        ),
    ]


TARGETS = _default_targets()

# ---------------------------------------------------------------------------
# 目标发现（借鉴上游 discovery：PATH、注册表卸载项、scoop、多根目录，取最新）
# ---------------------------------------------------------------------------


def _dedup_newest(paths: List[str]) -> List[str]:
    """去重（按真实路径）并按 mtime 倒序，最新的排第一。"""
    existing = [p for p in paths if p and os.path.isfile(p)]
    seen = set()
    out: List[str] = []
    try:
        existing.sort(key=lambda x: os.path.getmtime(x), reverse=True)
    except OSError:
        pass
    for p in existing:
        try:
            key = os.path.normcase(os.path.realpath(p))
        except OSError:
            key = os.path.normcase(os.path.abspath(p))
        if key in seen:
            continue
        seen.add(key)
        out.append(os.path.abspath(p))
    return out


def _registry_install_dirs() -> List[str]:
    """从 Windows 卸载注册表项里找 DisplayName 含 antigravity 的 InstallLocation。"""
    out: List[str] = []
    if os.name != "nt":
        return out
    try:
        import winreg
    except Exception:
        return out
    subkeys = (
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
        r"SOFTWARE\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
    )
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for sk in subkeys:
            try:
                with winreg.OpenKey(hive, sk) as key:
                    count = winreg.QueryInfoKey(key)[0]
                    for i in range(count):
                        try:
                            name = winreg.EnumKey(key, i)
                            with winreg.OpenKey(key, name) as sub:
                                try:
                                    disp, _ = winreg.QueryValueEx(sub, "DisplayName")
                                except OSError:
                                    continue
                                if "antigravity" not in str(disp).lower():
                                    continue
                                try:
                                    loc, _ = winreg.QueryValueEx(sub, "InstallLocation")
                                    if loc and os.path.isdir(str(loc)):
                                        out.append(str(loc))
                                except OSError:
                                    pass
                        except OSError:
                            pass
            except OSError:
                pass
    return out


def _candidate_roots() -> List[str]:
    roots: List[str] = []
    for var in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "ProgramData", "APPDATA"):
        p = os.environ.get(var)
        if not p:
            continue
        roots.append(p)
        roots.append(os.path.join(p, "Programs"))
    up = os.environ.get("USERPROFILE") or HOME
    roots.append(os.path.join(up, "scoop", "apps"))
    roots.append(os.path.join(up, ".local", "bin"))
    roots.extend(_registry_install_dirs())
    seen = set()
    out: List[str] = []
    for r in roots:
        if not r or not os.path.isdir(r):
            continue
        k = os.path.normcase(os.path.abspath(r))
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def _discover_manager() -> List[str]:
    cands: List[str] = []
    for exe in ("language_server.exe", "language_server"):
        w = shutil.which(exe)
        if w:
            cands.append(w)
    rel = os.path.join("resources", "bin", "language_server.exe")
    for root in _candidate_roots():
        cands += glob.glob(os.path.join(root, "*ntigravity*", rel))
        cands += glob.glob(os.path.join(root, "*ntigravity*", "*", rel))
    return _dedup_newest(cands)


def _discover_agy() -> List[str]:
    cands: List[str] = []
    w = shutil.which("agy")
    if w:
        cands.append(w)
    for root in _candidate_roots():
        for pat in (
            "agy.exe",
            os.path.join("bin", "agy.exe"),
            os.path.join("agy", "bin", "agy.exe"),
            os.path.join("agy", "*", "bin", "agy.exe"),
            os.path.join("agy", "agy.exe"),
            os.path.join("agy*", "agy.exe"),
        ):
            cands += glob.glob(os.path.join(root, pat))
    cands.append(os.path.join(HOME, r".gemini\bin\agy.exe"))
    return _dedup_newest(cands)


def _discover_ide() -> List[str]:
    """查找 Antigravity IDE 的 main.js（安装目录 / 注册表 / 便携布局）。"""
    cands: List[str] = []
    roots: List[str] = []
    for var in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"):
        p = os.environ.get(var)
        if p:
            roots.append(p)
            roots.append(os.path.join(p, "Programs"))
    roots.extend(_registry_install_dirs())
    rels = (
        os.path.join("resources", "app", "out", "main.js"),
        os.path.join("resources", "app", "main.js"),
        os.path.join("out", "main.js"),
    )
    seen = set()
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        key = os.path.normcase(os.path.abspath(root))
        if key in seen:
            continue
        seen.add(key)
        for base in (
            os.path.join(root, "Antigravity IDE"),
            os.path.join(root, "antigravity-ide"),
            os.path.join(root, "Antigravity"),
        ):
            for rel in rels:
                p = os.path.join(base, rel)
                if os.path.isfile(p):
                    cands.append(p)
        for rel in rels:
            cands += glob.glob(os.path.join(root, "*ntigravity*", rel))
    return _dedup_newest(cands)


def _discover_vscode() -> List[str]:
    """查找 VS Code 系编辑器里 google.google-antigravity 扩展的 extension.js。"""
    cands: List[str] = []
    roots: List[str] = []
    env = os.environ.get("VSCODE_EXTENSIONS")
    if env:
        roots.append(env)
    roots += [
        os.path.join(HOME, ".vscode", "extensions"),
        os.path.join(HOME, ".vscode-insiders", "extensions"),
        os.path.join(HOME, ".vscode-oss", "extensions"),
        os.path.join(HOME, ".vscode-server", "extensions"),
        os.path.join(HOME, ".vscode-server-insiders", "extensions"),
        os.path.join(HOME, ".cursor", "extensions"),
        os.path.join(HOME, ".windsurf", "extensions"),
    ]
    for root in roots:
        if root and os.path.isdir(root):
            cands += glob.glob(os.path.join(root, "google.google-antigravity-*", "extension.js"))
    return _dedup_newest(cands)


def discover_target_files(t: Target) -> List[str]:
    """按“最近修改优先”返回候选文件清单；失败返回空列表。"""
    try:
        if t.kind == "manager":
            return _discover_manager()
        if t.kind == "agy":
            return _discover_agy()
        if t.kind == "ide":
            return _discover_ide()
        if t.kind == "vscode":
            return _discover_vscode()
    except Exception:
        pass
    return []

# ---------------------------------------------------------------------------
# 配置与分析
# ---------------------------------------------------------------------------
CFG_DIR = os.path.join(APPDATA or HOME, ".agyfix")
CFG_FILE = os.path.join(CFG_DIR, "config.json")


def load_config() -> dict:
    try:
        with open(CFG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_config(cfg: dict) -> None:
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        with open(CFG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 外部规则库（rules.json）：不改程序即可适配新版本的签名/规则
# ---------------------------------------------------------------------------
# 路径固定为 %APPDATA%\.agyfix\rules.json，schema（agyfix-rules-1）：
#   {"$schema": "agyfix-rules-1",
#    "binary_gates": [{"target": "manager|agy", "name": "...", "sig": "<正则源码文本>",
#                      "patched": "<正则源码文本>", "fix": "<hex>", "offset": 0}],
#    "js_rules": [{"target": "ide|vscode", "name": "...", "pat": "...", "done": "...",
#                  "repl": "...", "keep_anchor": false}]}
# binary 条目追加进目标 gate 列表（静态扫描多一层备选）；js 条目按规则各自成为
# 独立 rule set 参与选组竞争。非法 JSON 整体忽略；字段缺失/正则编译失败的条目
# 跳过并记日志。远程更新：config rules_url / env AGYFIX_RULES_URL，https、≤1MB、
# JSON 校验通过才写盘并重扫。

RULES_FILE = os.path.join(CFG_DIR, "rules.json")
RULES_MAX_BYTES = 1 << 20  # 远程规则库大小上限
_RULES_BASE: Optional[dict] = None  # 首次应用时记录的内置规则基线（防重复叠加）
_RULES_APPLIED = 0


def _compile_ext_gate(entry, fallback_name: str) -> Tuple[Optional[Gate], str]:
    if not isinstance(entry, dict):
        return None, "entry must be an object"
    target = str(entry.get("target") or "")
    if target not in ("manager", "agy"):
        return None, 'target must be "manager" or "agy"'
    sig = entry.get("sig")
    patched = entry.get("patched")
    if not isinstance(sig, str) or not isinstance(patched, str) or not sig or not patched:
        return None, "sig/patched must be non-empty regex text"
    try:
        fix = bytes.fromhex(str(entry.get("fix") or ""))
    except ValueError:
        return None, "fix must be a hex string"
    if not fix:
        return None, "fix must not be empty"
    try:
        offset = int(entry.get("offset", 0) or 0)
    except (TypeError, ValueError):
        return None, "offset must be an integer"
    if not 0 <= offset <= 32:
        return None, "offset out of range"
    try:
        sig_rx = re.compile(sig.encode("latin1"), re.S)
        patched_rx = re.compile(patched.encode("latin1"), re.S)
    except re.error as e:
        return None, f"regex error: {e}"
    return Gate(name=str(entry.get("name") or fallback_name), sig=sig_rx, patched=patched_rx, fix=fix, offset=offset), ""


def _compile_ext_js_rule(entry, fallback_name: str) -> Tuple[Optional[JsRule], str]:
    if not isinstance(entry, dict):
        return None, "entry must be an object"
    target = str(entry.get("target") or "")
    if target not in ("ide", "vscode"):
        return None, 'target must be "ide" or "vscode"'
    pat = entry.get("pat")
    done = entry.get("done")
    repl = entry.get("repl")
    if not isinstance(pat, str) or not isinstance(done, str) or not isinstance(repl, str) or not pat or not done or not repl:
        return None, "pat/done/repl must be non-empty text"
    try:
        pat_rx = re.compile(pat.encode("latin1"), re.S)
        done_rx = re.compile(done.encode("latin1"), re.S)
    except re.error as e:
        return None, f"regex error: {e}"
    keep = bool(entry.get("keep_anchor", False))
    return JsRule(
        name=str(entry.get("name") or fallback_name),
        pat=pat_rx,
        done=done_rx,
        repl=repl.encode("latin1"),
        keep_anchor=keep,
    ), ""


def _compile_rules_object(obj) -> Tuple[Optional[dict], List[str]]:
    """把规则库 JSON 编译为 {target_key: (gates, js_rule_sets)}；顶层结构非法返回 (None, lines)。"""
    if not isinstance(obj, dict):
        return None, ["rules: top-level object expected"]
    bg = obj.get("binary_gates") or []
    jr = obj.get("js_rules") or []
    if not isinstance(bg, list) or not isinstance(jr, list):
        return None, ["rules: binary_gates / js_rules must be lists"]
    ext: dict = {t.key: ([], []) for t in TARGETS}
    lines: List[str] = []
    for i, entry in enumerate(bg):
        gate, err = _compile_ext_gate(entry, f"binary[{i}]")
        if gate is None:
            lines.append(tr("log_rules_bad_entry", name=f"binary_gates[{i}]", err=err))
            continue
        ext[str(entry.get("target"))][0].append(gate)
    for i, entry in enumerate(jr):
        rule, err = _compile_ext_js_rule(entry, f"js[{i}]")
        if rule is None:
            lines.append(tr("log_rules_bad_entry", name=f"js_rules[{i}]", err=err))
            continue
        ext[str(entry.get("target"))][1].append([rule])
    return ext, lines


def load_external_rules(path: str = RULES_FILE) -> Tuple[dict, List[str]]:
    """读取并编译外部规则库；文件不存在/无效 → ({}, 日志行)。"""
    if not path or not os.path.isfile(path):
        return {}, []
    try:
        with open(path, "r", encoding="utf-8") as f:
            obj = json.load(f)
    except Exception as e:
        return {}, [tr("log_rules_bad_json", err=f"{type(e).__name__}: {e}")]
    ext, lines = _compile_rules_object(obj)
    if ext is None:
        return {}, lines
    return ext, lines


def apply_external_rules(ext: dict) -> None:
    """把外部规则并入 TARGETS（可重复调用：总是基于内置规则基线重建，不会叠加）。"""
    global _RULES_BASE, _RULES_APPLIED
    if _RULES_BASE is None:
        _RULES_BASE = {t.key: (list(t.gates), [list(rs) for rs in t.js_rule_sets]) for t in TARGETS}
    n = 0
    for t in TARGETS:
        base_gates, base_sets = _RULES_BASE.get(t.key, ([], []))
        gates, sets = ext.get(t.key, ([], []))
        t.gates = list(base_gates) + list(gates)
        t.js_rule_sets = [list(rs) for rs in base_sets] + [list(rs) for rs in sets]
        n += len(gates) + sum(len(rs) for rs in sets)
    _RULES_APPLIED = n


def load_and_apply_rules_file(path: str = RULES_FILE) -> Tuple[int, List[str]]:
    """加载并应用外部规则库；返回（生效条数, 日志行）。"""
    ext, lines = load_external_rules(path)
    apply_external_rules(ext)
    return _RULES_APPLIED, lines


def external_rules_count() -> int:
    return _RULES_APPLIED


def parse_version_tuple(ver: str) -> Tuple[int, ...]:
    """提取版本号中的数字段（忽略前导 v/V 与后缀），用于比较更新版本。"""
    s = (ver or "").strip()
    if s[:1].lower() == "v":
        s = s[1:]
    core = re.split(r"[-+_]", s, maxsplit=1)[0]
    nums = [int(x) for x in re.findall(r"\d+", core)]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest: str, current: str = APP_VERSION) -> bool:
    a = parse_version_tuple(latest)
    b = parse_version_tuple(current)
    n = max(len(a), len(b))
    a += (0,) * (n - len(a))
    b += (0,) * (n - len(b))
    return a > b


def check_app_update(current: str = APP_VERSION, timeout: float = 8.0) -> dict:
    """仅在用户主动触发时通过 HTTPS 查询 GitHub 最新 Release，不发送任何本地数据。"""
    if not RELEASES_API_URL.lower().startswith("https://"):
        return {"ok": False, "error": "only https:// URLs are supported"}
    import urllib.request

    req = urllib.request.Request(
        RELEASES_API_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"AGY-Fix/{current}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(262144)
        data = json.loads(raw.decode("utf-8"))
        tag = str(data.get("tag_name") or "").strip()
        if not tag:
            return {"ok": False, "error": "missing tag_name"}
        latest = tag[1:] if tag[:1].lower() == "v" else tag
        html_url = str(data.get("html_url") or "").strip()
        if not html_url.startswith(REPO_URL):
            html_url = RELEASES_URL
        return {
            "ok": True,
            "latest": latest,
            "tag": tag,
            "has_update": is_newer_version(latest, current),
            "url": html_url,
        }
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def open_url_safe(url: str) -> bool:
    if not url or not url.lower().startswith("https://"):
        return False
    if os.environ.get("AGYFIX_SELFTEST") == "1":
        return True
    try:
        import webbrowser

        return bool(webbrowser.open(url, new=2))
    except Exception:
        return False


def fetch_rules_update(url: str, timeout: float = 10.0) -> Optional[str]:
    """拉取远程规则库（仅 https、≤1MB、JSON 校验通过才写盘）。

    成功返回 None；失败返回错误描述（调用方静默记日志即可）。
    """
    if not url:
        return "empty url"
    if not url.lower().startswith("https://"):
        return "only https:// URLs are supported"
    import urllib.request

    with urllib.request.urlopen(url, timeout=timeout) as resp:
        raw = resp.read(RULES_MAX_BYTES + 1)
    if len(raw) > RULES_MAX_BYTES:
        return "response larger than 1 MB"
    try:
        obj = json.loads(raw.decode("utf-8"))
    except Exception as e:
        return f"invalid JSON: {e}"
    ext, _lines = _compile_rules_object(obj)
    if ext is None:
        return "schema validation failed"
    tmp = RULES_FILE + ".tmp"
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        with open(tmp, "wb") as f:
            f.write(raw)
        os.replace(tmp, RULES_FILE)
    except Exception as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return f"write failed: {e}"
    return None


@dataclass
class Analysis:
    target: Target
    path: str
    exists: bool = False
    size: int = 0
    mtime: float = 0.0
    locked: bool = False
    status: str = "missing"  # patched / unpatched / unknown / missing / error
    reason: str = ""
    detail: str = ""
    plan: List[Tuple[Gate, int, int]] = field(default_factory=list)  # (gate, write_off, match_start)
    js_plan: List[Tuple[JsRule, int]] = field(default_factory=list)  # (rule, patch_match_count)
    version: str = ""
    error: str = ""
    dynamic: bool = False  # 二进制门禁由动态引擎（而非静态签名）定位


class FixError(Exception):
    """可直接展示给用户的错误。"""


class LockedError(FixError):
    def __init__(self, msg: str, procs: List[str]):
        super().__init__(msg)
        self.procs = procs


def fmt_size(n: int) -> str:
    if n >= 1 << 30:
        return f"{n / (1 << 30):.1f} GB"
    if n >= 1 << 20:
        return f"{n / (1 << 20):.1f} MB"
    if n >= 1 << 10:
        return f"{n / (1 << 10):.1f} KB"
    return f"{n} B"


def fmt_time(ts: float) -> str:
    try:
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return "-"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_locked(path: str) -> bool:
    if not os.path.isfile(path):
        return False
    # 杀毒/索引器扫描刚写入的大文件会短暂占用：重试几次再判定，避免误报
    for attempt in range(3):
        try:
            with open(path, "r+b"):
                return False
        except PermissionError:
            if attempt == 2:
                return True
            time.sleep(0.15)
        except OSError as e:
            if attempt == 2:
                return getattr(e, "winerror", 0) in (32, 33) or getattr(e, "errno", 0) in (13, 16)
            time.sleep(0.15)
    return True


_VER_CACHE: dict = {}


def _read_asar_package_version(asar_path: str) -> str:
    """从 Electron app.asar 头部读 package.json 的 version（借鉴上游 ASAR 解析）。"""
    try:
        with open(asar_path, "rb") as f:
            head = f.read(16)
            if len(head) < 16:
                return ""
            _, header_size, _, json_size = struct.unpack("<IIII", head)
            if json_size <= 0 or json_size > 64 * 1024 * 1024:
                return ""
            header = json.loads(f.read(json_size).decode("utf-8"))
            entry = (header.get("files") or {}).get("package.json")
            if not isinstance(entry, dict) or "offset" not in entry or "size" not in entry:
                return ""
            f.seek(8 + header_size + int(entry["offset"]))
            pkg = json.loads(f.read(int(entry["size"])).decode("utf-8"))
            return str(pkg.get("version", "") or "")
    except Exception:
        return ""


def find_asar_for_manager(manager_path: str) -> str:
    """从 language_server.exe 向上找 app.asar（resources/app.asar 等）。"""
    parent = os.path.dirname(os.path.abspath(manager_path))
    for _ in range(5):
        if not parent or parent == os.path.dirname(parent):
            break
        for sub in ("resources/app.asar", "resources/app1.asar", "app.asar", "app1.asar"):
            p = os.path.join(parent, *sub.split("/"))
            if os.path.isfile(p):
                return p
        parent = os.path.dirname(parent)
    return ""


def read_manager_version(path: str) -> str:
    """Antigravity 主程序版本 = app.asar 里 package.json 的 version（如 2.42.0）。"""
    if not path or not os.path.isfile(path):
        return ""
    try:
        st = os.stat(path)
        asar = find_asar_for_manager(path)
        am = os.path.getmtime(asar) if asar and os.path.isfile(asar) else 0.0
        key = ("mgr", path, st.st_size, st.st_mtime, asar, am)
        if key in _VER_CACHE:
            return _VER_CACHE[key]
        v = _read_asar_package_version(asar) if asar else ""
        _VER_CACHE[key] = v
        return v
    except Exception:
        return ""


def read_agy_version(t: Target, path: str = "") -> str:
    """真实版本号优先跑 `--version`（agy.version.json 可能滞后于实际二进制）；按 size/mtime 持久化缓存。"""
    if not path or not os.path.isfile(path):
        return ""
    try:
        st = os.stat(path)
    except OSError:
        return ""
    key = ("agy", path, st.st_size, st.st_mtime)
    if key in _VER_CACHE:
        return _VER_CACHE[key]
    # 持久化缓存：避免每次冷启动都拉起 325MB Go 二进制执行 --version
    try:
        cfg = load_config()
        vc = (cfg.get("ver_cache") or {}).get("agy")
        if (
            isinstance(vc, dict)
            and os.path.normcase(str(vc.get("path", ""))) == os.path.normcase(path)
            and int(vc.get("size", -1)) == st.st_size
            and abs(float(vc.get("mtime", -1.0)) - float(st.st_mtime)) < 0.01
            and vc.get("ver")
        ):
            v = str(vc["ver"])
            _VER_CACHE[key] = v
            return v
    except Exception:
        pass
    v = ""
    try:
        flags = 0x08000000 if os.name == "nt" else 0
        r = subprocess.run([path, "--version"], capture_output=True, timeout=8, creationflags=flags)
        txt = (r.stdout or b"").decode("utf-8", "ignore").strip().splitlines()
        if txt:
            m = re.match(r"^v?(\d+(?:\.\d+){1,3})", txt[0].strip())
            if m:
                v = m.group(1)
    except Exception:
        pass
    if not v and t.version_file:
        try:
            with open(os.path.join(HOME, t.version_file), "r", encoding="utf-8") as f:
                j = json.load(f)
            # json 是更新器写的快照：仅当记录的 size 与当前二进制一致才可信
            jsize = j.get("size")
            if jsize is None or int(jsize) == st.st_size:
                v = str(j.get("version", "") or "")
        except Exception:
            pass
    _VER_CACHE[key] = v
    if v:
        try:
            cfg = load_config()
            vmap = cfg.get("ver_cache")
            if not isinstance(vmap, dict):
                vmap = {}
            vmap["agy"] = {"path": path, "size": st.st_size, "mtime": st.st_mtime, "ver": v}
            cfg["ver_cache"] = vmap
            save_config(cfg)
        except Exception:
            pass
    return v


def _read_package_version(pkg_json: str) -> str:
    try:
        with open(pkg_json, "r", encoding="utf-8") as f:
            d = json.load(f)
        return str(d.get("version", "") or "")
    except Exception:
        return ""


def _nearest_package_version(path: str, max_up: int = 4) -> str:
    d = os.path.dirname(os.path.abspath(path))
    for _ in range(max_up):
        p = os.path.join(d, "package.json")
        if os.path.isfile(p):
            v = _read_package_version(p)
            if v:
                return v
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    return ""


def read_target_version(t: Target, path: str) -> str:
    if t.kind == "manager":
        return read_manager_version(path)
    if t.kind == "agy":
        return read_agy_version(t, path)
    if t.kind == "ide":
        return _nearest_package_version(path)
    if t.kind == "vscode":
        return _read_package_version(os.path.join(os.path.dirname(path), "package.json")) or _nearest_package_version(path, 2)
    return ""


def audit_widgets(win, tag: str = "AUDIT") -> int:
    """遍历控件树，找出被分配尺寸小于所需尺寸的控件（文字/按钮被裁）。仅自检用。"""
    try:
        win.update_idletasks()
        win.update()
    except Exception:
        pass
    bad = []
    total = 0

    def walk(wd, depth=0):
        nonlocal total
        try:
            kids = wd.winfo_children()
        except Exception:
            return
        for k in kids:
            try:
                if not k.winfo_ismapped():
                    continue
            except Exception:
                continue
            total += 1
            try:
                aw, rw = k.winfo_width(), k.winfo_reqwidth()
                ah, rh = k.winfo_height(), k.winfo_reqheight()
            except Exception:
                aw = rw = ah = rh = 0
            txt = ""
            try:
                txt = str(k.cget("text"))
            except Exception:
                try:
                    txt = str(getattr(k, "_text", ""))
                except Exception:
                    txt = ""
            cls = k.winfo_class()
            if (aw > 1 and rw > 0 and aw + 1 < rw) or (ah > 1 and rh > 0 and ah + 1 < rh):
                bad.append((cls, depth, txt[:40], aw, rw, ah, rh))
            walk(k, depth + 1)

    walk(win)
    print(f"{tag} widgets={total} clipped={len(bad)} scale={UI_SCALE}")
    for cls, depth, txt, aw, rw, ah, rh in bad[:40]:
        print(f"{tag}_CLIP {cls} d{depth} w={aw}/{rw} h={ah}/{rh} text={txt!r}")
    return len(bad)


def _analyze_js_target(a: Analysis, data: bytes) -> Analysis:
    t = a.target
    pending: List[Tuple[JsRule, int]] = []
    done_list: List[str] = []
    missing: List[str] = []
    # 选择规则集：优先采用“规则全部命中”的那一组（如扩展旧版 / 1.14+ / 通用形态 /
    # 外部规则库追加的独立组），其次取命中最多的一组；都未命中则保持默认组。
    rules = t.js_rules
    sets = [rs for rs in t.js_rule_sets if rs]
    if sets:
        best = None
        best_key = (-1, -1)
        for rs in sets:
            hits = sum(1 for r in rs if r.pat.search(data) or r.done.search(data))
            key = (1 if hits == len(rs) and hits > 0 else 0, hits)
            if key > best_key and hits > 0:
                best_key = key
                best = rs
        if best is not None:
            rules = best
    for r in rules:
        n_pat = sum(1 for _ in r.pat.finditer(data))
        n_done = sum(1 for _ in r.done.finditer(data))
        label = rule_label(r.name)
        if r.keep_anchor:
            # 注入式：锚点会保留；已注入次数 >= 锚点次数才算全部完成
            if n_done > 0 and n_done >= n_pat:
                done_list.append(label)
            elif n_done > 0 and n_pat > n_done:
                missing.append(tr("js_partial_inject", name=label))
            elif n_pat > 0:
                pending.append((r, n_pat))
            else:
                missing.append(label)
        else:
            if n_pat > 0:
                pending.append((r, n_pat))
            elif n_done > 0:
                done_list.append(label)
            else:
                missing.append(label)
    if pending and not missing:
        a.status = "unpatched"
        a.js_plan = pending
        items = tr("list_sep").join(f"{rule_label(r.name)} ×{n}" for r, n in pending)
        a.detail = tr("detail_js_hit", items=items)
    elif not pending and not missing and done_list:
        a.status = "patched"
        a.detail = tr("detail_js_done", items=tr("list_sep").join(done_list))
    elif not pending and len(missing) == len(rules):
        a.status = "unknown"
        a.reason = tr("reason_js_no_sig")
    else:
        a.status = "unknown"
        a.reason = tr("reason_js_partial", missing=", ".join(missing) if LANG == "en" else "、".join(missing))
    return a


_BIN_SCAN_LOCK = threading.Lock()


def _finditer_starts(rx: "re.Pattern[bytes]", data, chunk: int = 4 << 20, overlap: int = 4096) -> List[int]:
    """分片正则扫描并按时间预算让出 GIL，避免扫描大二进制时卡住 GUI 进度条与动画。"""
    n = len(data)
    if n <= chunk:
        return [m.start() for m in rx.finditer(data)]
    out: List[int] = []
    seen = set()
    pos = 0
    last_y = time.perf_counter()
    while pos < n:
        end = min(n, pos + chunk + overlap)
        for m in rx.finditer(data, pos, end):
            s = m.start()
            if (s < pos + chunk or end == n) and s not in seen:
                seen.add(s)
                out.append(s)
        if end == n:
            break
        pos += chunk
        now = time.perf_counter()
        if now - last_y >= 0.012:
            time.sleep(0.001)
            last_y = time.perf_counter()
    out.sort()
    return out


def _scan_gate_list(gates: List[Gate], data: bytes) -> Tuple[List[Tuple[Gate, int, int]], List[Tuple[Gate, int]], int]:
    """一组 Gate 的静态扫描：返回 (plan, patched_hits, matched_form_count)。

    借鉴上游：Go 可能把同一函数编译出多份实例；同形态全部未打时逐处都打。
    若同形态里已有已打实例（半补丁状态），把剩余未打的补齐即可。
    """
    plan: List[Tuple[Gate, int, int]] = []
    patched_hits: List[Tuple[Gate, int]] = []
    matched = 0
    with _BIN_SCAN_LOCK:
        for g in gates:
            u = _finditer_starts(g.sig, data)
            p = _finditer_starts(g.patched, data)
            if u:
                matched += 1
                for ms in u:
                    plan.append((g, ms + g.offset, ms))
            elif p:
                matched += 1
                patched_hits.append((g, p[0]))
    return plan, patched_hits, matched


def _fmt_gate_pairs(pairs: List[Tuple[Gate, int]]) -> str:
    counts: dict = {}
    order: List[str] = []
    for g, off in pairs:
        if g.name not in counts:
            counts[g.name] = [0, off]
            order.append(g.name)
        counts[g.name][0] += 1
    parts = []
    for nm in order:
        n, off = counts[nm]
        parts.append(f"{gate_label(nm)} @0x{off:x}" + (f" ×{n}" if n > 1 else ""))
    return tr("list_sep").join(parts)


def analyze_target(
    t: Target, path: str, check_locked: bool = True, allow_dynamic: bool = True
) -> Analysis:
    a = Analysis(target=t, path=path)
    if not path or not os.path.isfile(path):
        a.status = "missing"
        a.reason = tr("reason_missing_file")
        return a
    a.exists = True
    st = os.stat(path)
    a.size = st.st_size
    a.mtime = st.st_mtime
    a.version = read_target_version(t, path)
    if check_locked:
        a.locked = is_locked(path)

    def _run_on_data(data) -> Analysis:
        if t.kind in ("ide", "vscode"):
            return _analyze_js_target(a, bytes(data) if not isinstance(data, bytes) else data)
        plan, patched_hits, matched = _scan_gate_list(t.gates, data)
        if not plan and not matched and allow_dynamic:
            # 静态签名全部未命中 → 动态引擎兜底（伪 Gate 复用同一套扫描/写入/复核管道）
            dyn = dynamic_analyze_binary(a, data)
            if dyn:
                dp, dh, dm = _scan_gate_list(dyn, data)
                if dp or dh:
                    a.dynamic = True
                    plan += dp
                    patched_hits += dh
                    matched += dm
        if plan:
            a.status = "unpatched"
            a.plan = plan
            a.detail = tr("detail_binary_hit", items=_fmt_gate_pairs([(g, off) for g, off, _ in plan]))
        elif matched:
            a.status = "patched"
            a.detail = _fmt_gate_pairs([(g, ms + g.offset) for g, ms in patched_hits])
        else:
            a.status = "unknown"
            a.reason = tr("reason_no_gate_sig")
        return a

    try:
        if t.kind not in ("ide", "vscode") and a.size >= (1 << 20):
            # 大二进制优先使用 mmap 零拷贝只读扫描（退出上下文即关闭句柄，不占用文件）
            with open(path, "rb") as f:
                with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                    return _run_on_data(mm)
        with open(path, "rb") as f:
            data = f.read()
        return _run_on_data(data)
    except Exception as e:
        a.status = "error"
        a.error = f"{type(e).__name__}: {e}"
        return a


def resolve_path(t: Target, cfg: dict) -> str:
    custom = cfg.get(t.key)
    if custom:
        return custom
    found = discover_target_files(t)
    if found:
        return found[0]
    for c in t.candidates:
        if os.path.isfile(c):
            return c
    return t.candidates[0] if t.candidates else ""


def _kill_procs(names: List[str]) -> None:
    CREATE_NO_WINDOW = 0x08000000
    for n in names:
        try:
            subprocess.run(
                ["taskkill", "/F", "/IM", n],
                capture_output=True,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception:
            pass


# ---------------------------------------------------------------------------
# 轻量级撤销日志（Undo Journal）与三层安全回滚
# ---------------------------------------------------------------------------
UNDO_DIR = os.path.join(CFG_DIR, "undo")
SUPPORTED_THEMES = ("light", "dark", "system")
_MUTEX_HANDLE = None


def detect_system_dark() -> bool:
    """读取 Windows 应用深色模式设置；失败默认浅色。"""
    if os.name != "nt":
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as k:
            val, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
            return int(val) == 0
    except Exception:
        return False


def resolve_theme(pref: str) -> str:
    p = (pref or "light").strip().lower()
    if p == "dark":
        return "dark"
    if p == "system":
        return "dark" if detect_system_dark() else "light"
    return "light"


def undo_journal_path(key: str) -> str:
    return os.path.join(UNDO_DIR, f"{key}.json")


def _diff_span(before: bytes, after: bytes) -> dict:
    """计算两段字节的最小差异区间（用于 JS 撤销日志，逆向 100% 比特级无损）。"""
    nb, na = len(before), len(after)
    lim = min(nb, na)
    pre = 0
    # 加速：先按 4KB 块跳过相同前缀
    while pre + 4096 <= lim and before[pre : pre + 4096] == after[pre : pre + 4096]:
        pre += 4096
    while pre < lim and before[pre] == after[pre]:
        pre += 1
    suf = 0
    rem = lim - pre
    while suf + 4096 <= rem and before[nb - suf - 4096 : nb - suf] == after[na - suf - 4096 : na - suf]:
        suf += 4096
    while suf < rem and before[nb - 1 - suf] == after[na - 1 - suf]:
        suf += 1
    old_mid = before[pre : nb - suf]
    new_mid = after[pre : na - suf]
    return {
        "off": pre,
        "new_len": len(new_mid),
        "old_text": old_mid.decode("latin1"),
    }


def save_undo_journal(record: dict, base_dir: str = UNDO_DIR) -> Optional[str]:
    try:
        os.makedirs(base_dir, exist_ok=True)
        p = os.path.join(base_dir, f"{record['target']}.json")
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=2)
        os.replace(tmp, p)
        return p
    except Exception:
        return None


def load_undo_journal(key: str, base_dir: str = UNDO_DIR) -> Optional[dict]:
    p = os.path.join(base_dir, f"{key}.json")
    if not os.path.isfile(p):
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            j = json.load(f)
        return j if isinstance(j, dict) and j.get("schema") == "agyfix-undo-1" else None
    except Exception:
        return None


def has_valid_undo(t: Target, path: str, base_dir: str = UNDO_DIR) -> bool:
    """检查是否存在与当前目标文件精确匹配的撤销日志（不读全文件 hash，仅快速校验元信息）。"""
    if not path or not os.path.isfile(path):
        return False
    j = load_undo_journal(t.key, base_dir)
    if not j:
        return False
    try:
        if os.path.normcase(os.path.abspath(str(j.get("path", "")))) != os.path.normcase(os.path.abspath(path)):
            return False
        if os.path.getsize(path) != int(j.get("after_size", -1)):
            return False
        return True
    except Exception:
        return False


def has_usable_backup(t: Target, path: str) -> bool:
    """快速判断卡片上「还原」按钮是否应当启用（Tier 1 备份文件存在，或 Tier 2 撤销日志匹配）。"""
    if not path or not os.path.isfile(path):
        return False
    bak = path + t.backup_ext
    if os.path.isfile(bak):
        return True
    if has_valid_undo(t, path):
        return True
    return False


def _apply_undo_journal(t: Target, path: str, j: dict, log: Callable[[str, str], None]) -> Tuple[bool, Optional[str]]:
    """Tier 2：严格校验 SHA256 后按 Undo Journal 逆向写回原始字节。"""
    if os.path.getsize(path) != int(j.get("after_size", -1)):
        return False, "size mismatch"
    with open(path, "rb") as f:
        cur = f.read()
    if sha256_bytes(cur) != j.get("after_hash"):
        return False, "hash mismatch"
    log(tr("log_restore_tier2", title=target_title(t)), "info")
    if j.get("mode") == "js":
        buf = cur
        for step in reversed(j.get("steps") or []):
            off = int(step["off"])
            nlen = int(step["new_len"])
            old_mid = str(step["old_text"]).encode("latin1")
            buf = buf[:off] + old_mid + buf[off + nlen :]
        if sha256_bytes(buf) != j.get("before_hash"):
            return False, "restored hash mismatch"
        with open(path, "r+b") as f:
            f.seek(0)
            f.write(buf)
            f.truncate()
            f.flush()
            os.fsync(f.fileno())
    else:
        data = bytearray(cur)
        for op in reversed(j.get("ops") or []):
            off = int(op["off"])
            old_b = bytes.fromhex(op["old_hex"])
            new_b = bytes.fromhex(op["new_hex"])
            if bytes(data[off : off + len(new_b)]) != new_b:
                return False, f"unexpected bytes at 0x{off:x}"
            data[off : off + len(old_b)] = old_b
        out = bytes(data)
        if sha256_bytes(out) != j.get("before_hash"):
            return False, "restored hash mismatch"
        with open(path, "r+b") as f:
            f.seek(0)
            f.write(out)
            f.flush()
            os.fsync(f.fileno())
    return True, None


def can_tier3_unpatch(t: Target, path: str) -> Tuple[bool, str]:
    """Tier 3：无备份/无撤销日志时判断是否具备无损逆向移除补丁的条件。"""
    if not path or not os.path.isfile(path):
        return False, "missing"
    try:
        with open(path, "rb") as f:
            data = f.read()
    except Exception as e:
        return False, str(e)
    if t.kind == "agy":
        # agy 补丁仅覆写 cmp byte [rcx+8],0（80 79 08 00）为 48 85 c9 90，jcc 未动
        rx_in = re.compile(rb"\x48\x85\xc9\x0f\x84....\x48\x85\xc9\x90\x0f\x85....\x48\x89\xc8", re.S)
        rx_old = re.compile(rb"\x48\x85\xc0\x0f\x84....\x48\x85\xc0\x90\x0f\x85....", re.S)
        if rx_in.search(data) or rx_old.search(data):
            return True, "agy_inline"
        return False, "no_match"
    if t.kind == "vscode":
        if b'if((0,na.existsSync)(ha)){m.appendLine("[INSTALL] Existing binary found at "+ha+". Skipping version check and re-download.");return ha}' in data:
            return True, "vsc_114"
        if re.search(rb'if\(\(0,\w+\.existsSync\)\(\w+\)&&\(0,\w+\.existsSync\)\(\w+\+"\.agybak"\)\)\{return \w+\}', data):
            return True, "vsc_generic"
        return False, "no_match"
    # manager 补丁覆写了 je rel8 位移字节，无备份/日志无法无损恢复
    return False, "non_invertible"


def _apply_tier3_unpatch(t: Target, path: str, log: Callable[[str, str], None]) -> Tuple[bool, Optional[str]]:
    ok, kind = can_tier3_unpatch(t, path)
    if not ok:
        return False, tr("err_tier3_unsupported")
    with open(path, "rb") as f:
        raw = f.read()
    log(tr("log_restore_tier3", title=target_title(t)), "warn")
    if kind == "agy_inline":
        buf = bytearray(raw)
        n = 0
        for rx, repl in (
            (re.compile(rb"\x48\x85\xc9\x0f\x84....\x48\x85\xc9\x90\x0f\x85....\x48\x89\xc8", re.S), b"\x80\x79\x08\x00"),
            (re.compile(rb"\x48\x85\xc0\x0f\x84....\x48\x85\xc0\x90\x0f\x85....", re.S), b"\x80\x78\x08\x00"),
        ):
            for m in rx.finditer(raw):
                off = m.start() + 9
                buf[off : off + 4] = repl
                n += 1
        if n == 0:
            return False, tr("err_tier3_unsupported")
        with open(path, "r+b") as f:
            f.seek(0)
            f.write(buf)
            f.flush()
            os.fsync(f.fileno())
        return True, None
    if kind == "vsc_114":
        snippet = b'if((0,na.existsSync)(ha)){m.appendLine("[INSTALL] Existing binary found at "+ha+". Skipping version check and re-download.");return ha}'
        new = raw.replace(snippet, b"")
    else:
        new = re.sub(rb'if\(\(0,\w+\.existsSync\)\(\w+\)&&\(0,\w+\.existsSync\)\(\w+\+"\.agybak"\)\)\{return \w+\}', b"", raw)
    if new == raw:
        return False, tr("err_tier3_unsupported")
    with open(path, "r+b") as f:
        f.seek(0)
        f.write(new)
        f.truncate()
        f.flush()
        os.fsync(f.fileno())
    return True, None


def acquire_single_instance() -> bool:
    """Windows 单实例互斥体；若已在运行则唤醒现有窗口并返回 False。"""
    global _MUTEX_HANDLE
    if os.name != "nt":
        return True
    try:
        k32 = ctypes.windll.kernel32
        u32 = ctypes.windll.user32
        k32.CreateMutexW.restype = ctypes.c_void_p
        h = k32.CreateMutexW(None, False, "Local\\AGYFix_SingleInstance_Mutex")
        err = k32.GetLastError()
        _MUTEX_HANDLE = h
        if err == 183:  # ERROR_ALREADY_EXISTS
            hwnd = 0
            for title in (STRINGS["zh"]["app_title"], STRINGS["en"]["app_title"]):
                hwnd = u32.FindWindowW(None, title)
                if hwnd:
                    break
            if hwnd:
                if u32.IsIconic(hwnd):
                    u32.ShowWindow(hwnd, 9)  # SW_RESTORE
                else:
                    u32.ShowWindow(hwnd, 5)  # SW_SHOW
                u32.SetForegroundWindow(hwnd)
            return False
    except Exception:
        pass
    return True


def patch_target(
    t: Target,
    path: str,
    log: Callable[[str, str], None],
    *,
    allow_dynamic: bool = True,
    record_undo: bool = True,
    undo_dir: str = UNDO_DIR,
) -> Tuple[bool, Optional[str]]:
    """返回 (是否执行了写入, 错误信息)。日志回调实时输出。"""
    a = analyze_target(t, path, allow_dynamic=allow_dynamic)
    title = target_title(t)
    if a.status == "missing":
        return False, a.reason or tr("reason_missing_file")
    if a.status == "error":
        return False, a.error or tr("st_error")
    if a.status == "unknown":
        return False, a.reason or tr("st_unknown")
    if a.status == "patched":
        log(tr("log_fix_already_detail", title=title, detail=a.detail), "ok")
        return False, None
    if a.locked:
        # 版本探测子进程刚退出 / 杀毒扫描新二进制时可能短暂占用，稍等后重判
        deadline = time.time() + 6.0
        while a.locked and time.time() < deadline:
            time.sleep(0.3)
            a.locked = is_locked(path)
    if a.locked:
        raise LockedError(tr("err_locked_running", title=title), t.proc_names)
    is_js = t.kind in ("ide", "vscode")
    if not (a.js_plan if is_js else a.plan):
        return False, tr("err_no_plan")

    log(tr("log_patch_start", title=title, path=path), "info")
    with open(path, "rb") as f:
        raw = f.read()
    before_hash = sha256_bytes(raw)

    bak = path + t.backup_ext
    if os.path.exists(bak):
        try:
            same = os.path.getsize(bak) == len(raw) and filecmp.cmp(path, bak, shallow=False)
        except OSError:
            same = False
        if not same:
            shutil.copy2(path, bak)
            log(tr("log_backup_refreshed", name=os.path.basename(bak), size=fmt_size(len(raw))), "warn")
        else:
            log(tr("log_backup_current", name=os.path.basename(bak)), "dim")
    else:
        shutil.copy2(path, bak)
        log(tr("log_backup_created", name=os.path.basename(bak), size=fmt_size(len(raw))), "dim")

    if is_js:
        new = raw
        applied = 0
        steps: List[dict] = []
        for r, _n in a.js_plan:
            prev = new
            new, cnt = r.pat.subn(r.repl, new)
            applied += cnt
            if cnt and new != prev:
                steps.append(_diff_span(prev, new))
            log(tr("log_js_rule_applied", rule=rule_label(r.name), cnt=cnt), "info")
        if new == raw:
            return False, tr("err_no_byte_change")
        try:
            with open(path, "r+b") as f:
                f.seek(0)
                f.write(new)
                f.truncate()
                f.flush()
                os.fsync(f.fileno())
        except PermissionError as e:
            raise LockedError(tr("err_write_locked", title=title), t.proc_names) from e
        after_hash = sha256_bytes(new)
        a2 = analyze_target(t, path, check_locked=False, allow_dynamic=allow_dynamic)
        if a2.status != "patched":
            return True, tr("err_verify_failed", status=a2.status, reason=a2.reason)
        if record_undo and steps:
            jp = save_undo_journal(
                {
                    "schema": "agyfix-undo-1",
                    "target": t.key,
                    "mode": "js",
                    "path": os.path.abspath(path),
                    "version": a.version,
                    "before_size": len(raw),
                    "after_size": len(new),
                    "before_hash": before_hash,
                    "after_hash": after_hash,
                    "steps": steps,
                    "ts": int(time.time()),
                },
                base_dir=undo_dir,
            )
            if jp:
                log(tr("log_undo_saved", name=os.path.basename(jp)), "dim")
        log(
            tr(
                "log_js_verify_ok",
                title=title,
                before=before_hash[:8],
                after=after_hash[:8],
                applied=applied,
                n1=len(raw),
                n2=len(new),
            ),
            "ok",
        )
        return True, None

    data = bytearray(raw)

    written = 0
    changed = 0
    ops: List[dict] = []
    for g, off, _ms in a.plan:
        old = bytes(data[off : off + len(g.fix)])
        data[off : off + len(g.fix)] = g.fix
        ops.append({"off": off, "old_hex": old.hex(), "new_hex": g.fix.hex()})
        written += len(g.fix)
        changed += sum(1 for x, y in zip(old, g.fix) if x != y)
        log(tr("log_write_bytes", n=len(g.fix), off=off, old=old.hex(" "), new=g.fix.hex(" ")), "info")

    try:
        with open(path, "r+b") as f:
            f.seek(0)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    except PermissionError as e:
        raise LockedError(tr("err_write_locked", title=title), t.proc_names) from e

    after_hash = sha256_bytes(bytes(data))
    a2 = analyze_target(t, path, check_locked=False, allow_dynamic=allow_dynamic)
    if a2.status != "patched":
        return True, tr("err_verify_failed", status=a2.status, reason=a2.reason)
    if record_undo and ops:
        jp = save_undo_journal(
            {
                "schema": "agyfix-undo-1",
                "target": t.key,
                "mode": "binary",
                "path": os.path.abspath(path),
                "version": a.version,
                "before_size": len(raw),
                "after_size": len(data),
                "before_hash": before_hash,
                "after_hash": after_hash,
                "ops": ops,
                "ts": int(time.time()),
            },
            base_dir=undo_dir,
        )
        if jp:
            log(tr("log_undo_saved", name=os.path.basename(jp)), "dim")
    log(
        tr(
            "log_bin_verify_ok",
            title=title,
            before=before_hash[:8],
            after=after_hash[:8],
            written=written,
            changed=changed,
        ),
        "ok",
    )
    return True, None


def restore_target(
    t: Target,
    path: str,
    log: Callable[[str, str], None],
    *,
    allow_tier3: bool = False,
    undo_dir: str = UNDO_DIR,
) -> Optional[str]:
    """三层安全回滚：Tier 1（有效 .agybak）→ Tier 2（Undo Journal）→ Tier 3（可选逆向）。"""
    title = target_title(t)
    if not path or not os.path.isfile(path):
        return tr("err_restore_missing_file")
    if is_locked(path):
        raise LockedError(tr("err_locked_running", title=title), t.proc_names)

    bak = path + t.backup_ext
    tier1_err = ""
    if os.path.exists(bak):
        # 备份本身可能在上游工具“重复打补丁”时被已打补丁的文件覆盖过
        if analyze_target(t, bak, check_locked=False).status == "patched":
            tier1_err = tr("err_backup_is_patched")
        elif t.kind not in ("ide", "vscode") and os.path.getsize(bak) != os.path.getsize(path):
            tier1_err = tr("msg_restore_backup_stale", bak=os.path.basename(bak))
        else:
            log(tr("log_restore_start", title=title, bak=os.path.basename(bak), path=os.path.basename(path)), "info")
            shutil.copy2(bak, path)
            a = analyze_target(t, path, check_locked=False)
            log(
                tr("log_restore_done", status=a.status, detail=tr("log_restore_detail", detail=a.detail) if a.detail else ""),
                "ok",
            )
            return None

    # Tier 2：尝试精确撤销日志（即使 .agybak 被删除/污染/过期也可无损还原）
    j = load_undo_journal(t.key, undo_dir)
    if j and os.path.normcase(os.path.abspath(str(j.get("path", "")))) == os.path.normcase(os.path.abspath(path)):
        ok2, _err2 = _apply_undo_journal(t, path, j, log)
        if ok2:
            a = analyze_target(t, path, check_locked=False)
            log(
                tr("log_restore_done", status=a.status, detail=tr("log_restore_detail", detail=a.detail) if a.detail else ""),
                "ok",
            )
            return None

    # Tier 3：显式确认后的尽力逆向移除
    if allow_tier3:
        ok3, err3 = _apply_tier3_unpatch(t, path, log)
        if ok3:
            a = analyze_target(t, path, check_locked=False)
            log(
                tr("log_restore_done", status=a.status, detail=tr("log_restore_detail", detail=a.detail) if a.detail else ""),
                "ok",
            )
            return None
        return err3

    return tier1_err or tr("err_no_backup", name=os.path.basename(bak))


NET_HOSTS = [
    "daily-cloudcode-pa.googleapis.com",
    "oauth2.googleapis.com",
    "generativelanguage.googleapis.com",
    "www.googleapis.com",
]


def classify_latency(ms: Optional[float]) -> str:
    """按标准 TCP+TLS 握手延迟分级：
    <=300ms excellent | <=800ms good | <=1500ms fair | <=3000ms poor | >3000ms severe | None fail
    """
    if ms is None:
        return "fail"
    if ms <= 300:
        return "excellent"
    if ms <= 800:
        return "good"
    if ms <= 1500:
        return "fair"
    if ms <= 3000:
        return "poor"
    return "severe"


def summarize_network_results(results: List[dict]) -> dict:
    """聚合网络检测结果并返回整体评级与平均/最大延迟。"""
    total = len(results)
    ok_ms = [float(r["ms"]) for r in results if r.get("ok") and r.get("ms") is not None]
    bad = sum(1 for r in results if not r.get("ok"))
    avg_ms = int(round(sum(ok_ms) / len(ok_ms))) if ok_ms else None
    max_ms = int(round(max(ok_ms))) if ok_ms else None
    if bad == total or not ok_ms:
        overall = "all_bad"
    elif bad > 0:
        overall = "partial"
    else:
        overall = classify_latency(max_ms)
    return {
        "total": total,
        "bad": bad,
        "ok_count": len(ok_ms),
        "avg_ms": avg_ms,
        "max_ms": max_ms,
        "overall": overall,
    }


def network_check_detailed(timeout: float = 6.0) -> List[dict]:
    out: List[dict] = []
    for host in NET_HOSTS:
        t0 = time.time()
        try:
            s = socket.create_connection((host, 443), timeout=timeout)
            ctx = ssl.create_default_context()
            ss = ctx.wrap_socket(s, server_hostname=host)
            ver = ss.version() or "TLS"
            ms = (time.time() - t0) * 1000.0
            ss.close()
            tier = classify_latency(ms)
            out.append({
                "host": host,
                "ok": True,
                "ms": ms,
                "tls": ver,
                "tier": tier,
                "info": f"{ver} · {ms:.0f} ms",
            })
        except Exception as e:
            out.append({
                "host": host,
                "ok": False,
                "ms": None,
                "tls": "",
                "tier": "fail",
                "info": f"{type(e).__name__}: {e}",
            })
    return out


def network_check(timeout: float = 6.0) -> List[Tuple[str, bool, str]]:
    return [(r["host"], bool(r["ok"]), str(r["info"])) for r in network_check_detailed(timeout=timeout)]


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------
def run_gui() -> int:
    import tkinter as tk
    import tkinter.font as tkfont
    from tkinter import filedialog, messagebox, ttk

    _cfg0 = load_config()
    set_language(detect_initial_language(_cfg0))
    # 外部规则库：启动即加载本地 rules.json（配置了远程更新源才额外拉取）
    _n_rules, _rules_lines = load_and_apply_rules_file()

    class _SlimSB(tk.Canvas):
        """深色细滚动条。"""

        def __init__(self, master, command, bg="#0b1220", track="#1e293b", thumb="#475569", width=10):
            self._u = max(1.0, float(UI_SCALE))
            super().__init__(master, width=max(6, int(round(width * self._u))), height=1, bg=bg, highlightthickness=0, bd=0)
            self._cmd = command
            self._track = track
            self._thumb = thumb
            self._first = 0.0
            self._last = 1.0
            self._drag = None
            self.bind("<Configure>", lambda e: self._draw())
            self.bind("<Button-1>", self._click)
            self.bind("<B1-Motion>", self._drag_move)
            self.bind("<ButtonRelease-1>", lambda e: setattr(self, "_drag", None))

        def set(self, first, last):
            self._first = float(first)
            self._last = float(last)
            self._draw()

        def _draw(self):
            self.delete("all")
            sc = self._u
            h = max(self.winfo_height(), 20)
            w = max(self.winfo_width(), 8)
            lw = max(2, int(round(4 * sc)))
            pad = max(2, int(round(2 * sc)))
            min_thumb = int(round(20 * sc))
            self.create_line(w / 2.0, pad, w / 2.0, h - pad, fill=self._track, width=lw, capstyle="round")
            span = max(0.02, self._last - self._first)
            y1 = pad + (h - 2 * pad) * self._first
            y2 = pad + (h - 2 * pad) * (self._first + span)
            if y2 - y1 < min_thumb:
                y2 = min(h - pad, y1 + min_thumb)
                y1 = max(pad, y2 - min_thumb)
            self.create_line(w / 2.0, y1, w / 2.0, y2, fill=self._thumb, width=lw, capstyle="round")

        def _click(self, e):
            h = max(self.winfo_height(), 20)
            frac = (e.y - 2) / max(1, h - 4)
            span = max(0.02, self._last - self._first)
            new_first = min(max(0.0, frac - span / 2.0), max(0.0, 1.0 - span))
            self._cmd("moveto", new_first)
            self._drag = (e.y, new_first)

        def _drag_move(self, e):
            if not self._drag:
                return
            h = max(self.winfo_height(), 20)
            y0, f0 = self._drag
            span = max(0.02, self._last - self._first)
            new_first = min(max(0.0, f0 + (e.y - y0) / max(1, h - 4)), max(0.0, 1.0 - span))
            self._cmd("moveto", new_first)

    def _round_rect(cv, x1, y1, x2, y2, r, **kw):
        r = max(0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
        pts = [
            x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y1 + r, x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2,
            x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r,
            x1, y1 + r, x1, y1,
        ]
        kw.setdefault("outline", "")
        return cv.create_polygon(pts, smooth=True, splinesteps=18, **kw)

    _RR_CACHE: dict = {}

    def _pil_round_rect_photo(w: int, h: int, r: float, fill: str, bg: str = "", outline: str = "", outline_w: int = 1):
        """使用 PIL 4× 超采样绘制带透明抗锯齿圆角的 PhotoImage（不可用则返回 None）。"""
        key = (w, h, int(round(r * 2)), fill, outline, outline_w)
        cached = _RR_CACHE.get(key)
        if cached is not None:
            return cached
        try:
            from PIL import Image, ImageDraw, ImageTk

            ss = 4
            sw_i, sh_i = max(1, w * ss), max(1, h * ss)
            im = Image.new("RGBA", (sw_i, sh_i), (0, 0, 0, 0))
            dr = ImageDraw.Draw(im)
            pad = max(0, int(round(ss * 0.5))) if outline else 0
            dr.rounded_rectangle(
                [pad, pad, sw_i - 1 - pad, sh_i - 1 - pad],
                radius=max(0, r * ss),
                fill=fill,
                outline=outline if outline else None,
                width=max(1, outline_w * ss) if outline else 0,
            )
            im = im.resize((max(1, w), max(1, h)), Image.LANCZOS)
            photo = ImageTk.PhotoImage(im)
            if len(_RR_CACHE) > 256:
                _RR_CACHE.clear()
            _RR_CACHE[key] = photo
            return photo
        except Exception:
            return None

    _HERO_BG_CACHE: dict = {}

    def _pil_hero_bg_photo(w: int, h: int, dark: bool = True):
        """快速绘制平滑渐变 Hero 背景（浅色/深色双主题适配，无逐像素循环）。"""
        key = (w, h, bool(dark))
        cached = _HERO_BG_CACHE.get(key)
        if cached is not None:
            return cached
        try:
            from PIL import Image, ImageDraw, ImageFilter, ImageTk

            w = max(2, int(w))
            h = max(2, int(h))
            strip = Image.new("RGB", (w, 1), (15, 23, 42) if dark else (244, 248, 254))
            sd = ImageDraw.Draw(strip)
            if dark:
                for x in range(w):
                    t = x / max(1, w - 1)
                    if t < 0.35:
                        u = t / 0.35
                        rgb = (int(11 + 9 * u), int(19 + 15 * u), int(43 + 23 * u))
                    elif t < 0.72:
                        u = (t - 0.35) / 0.37
                        rgb = (int(20 - 5 * u), int(34 - 11 * u), int(66 - 24 * u))
                    else:
                        rgb = (15, 23, 42)
                    sd.point((x, 0), fill=rgb)
                im = strip.resize((w, h), Image.NEAREST)
                glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                gd = ImageDraw.Draw(glow)
                gd.ellipse([-h * 0.25, -h * 0.65, h * 1.85, h * 1.4], fill=(59, 130, 246, 52))
                gd.ellipse([w * 0.26, -h * 1.1, w * 0.56, h * 0.7], fill=(99, 102, 241, 30))
                glow = glow.filter(ImageFilter.GaussianBlur(radius=max(8, int(h * 0.26))))
                im = Image.alpha_composite(im.convert("RGBA"), glow)
                solid = Image.new("RGBA", (w, h), (15, 23, 42, 255))
                mask_strip = Image.new("L", (w, 1), 0)
                msd = ImageDraw.Draw(mask_strip)
                fx0, fx1 = int(w * 0.60), int(w * 0.74)
                for x in range(fx0, w):
                    val = 255 if x >= fx1 else int(255 * (x - fx0) / max(1, fx1 - fx0))
                    msd.point((x, 0), fill=val)
                mask = mask_strip.resize((w, h), Image.NEAREST)
                im = Image.composite(solid, im, mask).convert("RGB")
                ImageDraw.Draw(im).line([(0, h - 1), (w - 1, h - 1)], fill=(30, 41, 59))
            else:
                for x in range(w):
                    t = x / max(1, w - 1)
                    if t < 0.45:
                        u = t / 0.45
                        rgb = (int(232 + 10 * u), int(241 + 6 * u), int(254))
                    else:
                        u = (t - 0.45) / 0.55
                        rgb = (int(242 + 6 * u), int(247 + 4 * u), int(254 + 1 * u))
                    sd.point((x, 0), fill=rgb)
                im = strip.resize((w, h), Image.NEAREST)
                glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                gd = ImageDraw.Draw(glow)
                gd.ellipse([-h * 0.25, -h * 0.65, h * 1.85, h * 1.35], fill=(59, 130, 246, 26))
                gd.ellipse([w * 0.28, -h * 1.0, w * 0.58, h * 0.75], fill=(99, 102, 241, 16))
                glow = glow.filter(ImageFilter.GaussianBlur(radius=max(8, int(h * 0.26))))
                im = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")
                ImageDraw.Draw(im).line([(0, h - 1), (w - 1, h - 1)], fill=(219, 228, 240))
            photo = ImageTk.PhotoImage(im)
            if len(_HERO_BG_CACHE) > 8:
                _HERO_BG_CACHE.clear()
            _HERO_BG_CACHE[key] = photo
            return photo
        except Exception:
            return None

    class PillButton(tk.Canvas):
        """抗锯齿圆角按钮：兼容 tk.Button 常用接口 (state/text/bg/fg/activebackground/outline/command)。"""

        def __init__(
            self,
            master,
            text="",
            command=None,
            primary=False,
            danger=False,
            width=0,
            font=None,
            padx=15,
            pady=7,
            bg=None,
            fg=None,
            hover=None,
            disabled_fg=None,
            outline="",
            radius=9,
            **kw,
        ):
            parent_bg = "#ffffff"
            try:
                parent_bg = master.cget("bg")
            except Exception:
                pass
            super().__init__(master, highlightthickness=0, bd=0, bg=parent_bg, **kw)
            if primary:
                bg = bg or "#2563eb"
                fg = fg or "#ffffff"
                hover = hover or "#1d4ed8"
            elif danger:
                bg = bg or "#fff1f2"
                fg = fg or "#be123c"
                hover = hover or "#ffe4e6"
            else:
                bg = bg or "#f1f5f9"
                fg = fg or "#334155"
                hover = hover or "#e2e8f0"
            self._text = text
            self._command = command
            self._state = "normal"
            self._bg = bg
            self._fg = fg
            self._hover = hover
            self._dfg = disabled_fg
            self._font = font or ("Microsoft YaHei UI", 9)
            _sc = max(1.0, float(UI_SCALE))
            self._padx = max(2, int(round(padx * _sc)))
            self._pady = max(2, int(round(pady * _sc)))
            self._min_chars = width or 0
            self._outline = outline
            self._radius = radius * _sc if radius is not None else None
            self._parent_bg = parent_bg
            self._img_ref = None
            self._hovered = False
            self._render_key = None
            self.bind("<Enter>", self._on_enter)
            self.bind("<Leave>", self._on_leave)
            self.bind("<ButtonRelease-1>", self._on_click)
            self._render()

        def _render(self):
            active = self._state == "normal"
            fill = self._hover if (self._hovered and active) else self._bg
            fg = self._fg if active else (self._dfg or self._fg)
            try:
                pbg = self.cget("background") or self._parent_bg
            except Exception:
                pbg = self._parent_bg
            rkey = (self._text, fill, fg, self._outline, pbg, self._font, self._padx, self._pady, self._min_chars, self._radius)
            if rkey == self._render_key:
                return
            self._render_key = rkey
            self.delete("all")
            try:
                f = tkfont.Font(font=self._font)
                tw = f.measure(self._text or "")
                th = f.metrics("linespace")
            except Exception:
                tw, th = 10 * len(self._text or ""), 18
            _sc = max(1.0, float(UI_SCALE))
            min_w = int(round(self._min_chars * 9 * _sc)) if self._min_chars else 0
            w = max(min_w, tw + 2 * self._padx, int(round(28 * _sc)))
            h = max(th + 2 * self._pady, int(round(28 * _sc)))
            tk.Canvas.configure(self, width=w, height=h)
            r = min(self._radius, h / 2.0) if self._radius is not None else h / 2.0
            photo = _pil_round_rect_photo(w, h, r, fill, pbg, self._outline, 1)
            if photo is not None:
                self._img_ref = photo
                self.create_image(0, 0, image=photo, anchor="nw")
            elif self._outline:
                _round_rect(self, 0, 0, w - 1, h - 1, r, fill=fill, outline=self._outline, width=1)
            else:
                _round_rect(self, 0, 0, w, h, r, fill=fill)
            self.create_text(w / 2.0, h / 2.0 + 0.5, text=self._text, fill=fg, font=self._font)

        def _on_enter(self, _e=None):
            self._hovered = True
            try:
                self.configure(cursor="hand2" if self._state == "normal" else "arrow")
            except Exception:
                pass
            self._render()

        def _on_leave(self, _e=None):
            self._hovered = False
            self._render()

        def _on_click(self, _e=None):
            if self._state != "normal":
                return
            try:
                x = self.winfo_pointerx() - self.winfo_rootx()
                y = self.winfo_pointery() - self.winfo_rooty()
                if not (0 <= x <= self.winfo_width() and 0 <= y <= self.winfo_height()):
                    return
            except Exception:
                pass
            if self._command:
                self._command()

        def configure(self, cnf=None, **kw):
            if isinstance(cnf, dict):
                kw = {**cnf, **kw}
                cnf = None
            kw = {str(k).lower(): v for k, v in kw.items()}
            changed = False
            if "text" in kw:
                self._text = kw.pop("text")
                changed = True
            if "state" in kw:
                self._state = "disabled" if str(kw.pop("state")) == "disabled" else "normal"
                changed = True
            if "command" in kw:
                self._command = kw.pop("command")
            if "font" in kw:
                self._font = kw.pop("font")
                changed = True
            if "padx" in kw:
                self._padx = kw.pop("padx")
                changed = True
            if "pady" in kw:
                self._pady = kw.pop("pady")
                changed = True
            if "width" in kw:
                v = kw.pop("width")
                self._min_chars = 0 if isinstance(v, str) else v
                changed = True
            if "bg" in kw:
                self._bg = kw.pop("bg")
                changed = True
            if "fg" in kw:
                self._fg = kw.pop("fg")
                changed = True
            if "outline" in kw:
                self._outline = kw.pop("outline")
                changed = True
            if "activebackground" in kw:
                self._hover = kw.pop("activebackground")
                changed = True
            if "disabledforeground" in kw:
                self._dfg = kw.pop("disabledforeground")
                changed = True
            kw.pop("disabledbackground", None)
            kw.pop("activeforeground", None)
            kw.pop("relief", None)
            kw.pop("bd", None)
            if "cursor" in kw:
                try:
                    super().configure(cursor=kw.pop("cursor"))
                except Exception:
                    kw.pop("cursor", None)
            if cnf is not None or kw:
                try:
                    if cnf is not None:
                        super().configure(cnf)
                    else:
                        super().configure(**kw)
                except Exception:
                    pass
            if changed:
                self._render()
            return None

        config = configure

        def cget(self, key):
            k = str(key).lower()
            if k == "state":
                return self._state
            if k == "text":
                return self._text
            if k == "command":
                return self._command
            if k == "bg":
                return self._bg
            return super().cget(key)

    class PillLabel(tk.Canvas):
        """抗锯齿圆角状态胶囊。"""

        def __init__(self, master, text="", bg="#e2e8f0", fg="#334155", outline="", font=None, padx=12, pady=4):
            parent_bg = "#ffffff"
            try:
                parent_bg = master.cget("bg")
            except Exception:
                pass
            super().__init__(master, highlightthickness=0, bd=0, bg=parent_bg)
            self._text = text
            self._bg = bg
            self._fg = fg
            self._outline = outline
            self._parent_bg = parent_bg
            self._img_ref = None
            self._render_key = None
            self._font = font or ("Microsoft YaHei UI", 9, "bold")
            _sc = max(1.0, float(UI_SCALE))
            self._padx = max(2, int(round(padx * _sc)))
            self._pady = max(2, int(round(pady * _sc)))
            self._render()

        def _render(self):
            rkey = (self._text, self._bg, self._fg, self._outline, self._parent_bg, self._font, self._padx, self._pady)
            if rkey == self._render_key:
                return
            self._render_key = rkey
            self.delete("all")
            try:
                f = tkfont.Font(font=self._font)
                tw = f.measure(self._text)
                th = f.metrics("linespace")
            except Exception:
                tw, th = 10 * len(self._text), 18
            w = tw + 2 * self._padx
            h = th + 2 * self._pady
            tk.Canvas.configure(self, width=w, height=h)
            photo = _pil_round_rect_photo(w, h, h / 2.0, self._bg, self._parent_bg, self._outline, 1)
            if photo is not None:
                self._img_ref = photo
                self.create_image(0, 0, image=photo, anchor="nw")
            elif self._outline:
                _round_rect(self, 0, 0, w - 1, h - 1, h / 2.0, fill=self._bg, outline=self._outline, width=1)
            else:
                _round_rect(self, 0, 0, w, h, h / 2.0, fill=self._bg)
            self.create_text(w / 2.0, h / 2.0 + 0.5, text=self._text, fill=self._fg, font=self._font)

        def set(self, text=None, bg=None, fg=None, outline=None):
            if text is not None:
                self._text = text
            if bg is not None:
                self._bg = bg
            if fg is not None:
                self._fg = fg
            if outline is not None:
                self._outline = outline
            self._render()

        def configure(self, cnf=None, **kw):
            if isinstance(cnf, dict):
                kw = {**cnf, **kw}
            kw = {str(k).lower(): v for k, v in kw.items()}
            if "text" in kw:
                self._text = kw.pop("text")
            if "bg" in kw:
                self._bg = kw.pop("bg")
            if "fg" in kw:
                self._fg = kw.pop("fg")
            if "outline" in kw:
                self._outline = kw.pop("outline")
            if kw:
                try:
                    super().configure(**kw)
                except Exception:
                    pass
            self._render()
            return None

        config = configure

    # ---- 配色（支持浅色 / 深色 / 跟随系统）----
    def _build_palette(mode: str) -> dict:
        if mode == "dark":
            return dict(
                BG="#0f172a",
                CARD="#172033",
                BORDER="#263349",
                SHADOW="#0a101d",
                TEXT="#f1f5f9",
                SUB="#94a3b8",
                MUTED="#64748b",
                PRIMARY="#3b82f6",
                PRIMARY_HOVER="#2563eb",
                DANGER="#fb7185",
                OK="#34d399",
                WARN="#fbbf24",
                GRAY="#64748b",
                LOG_BG="#080d19",
                LOG_FG="#e2e8f0",
                LOG_HEAD="#111827",
                LOG_BD="#1e293b",
                LOG_TITLE="#e2e8f0",
                LOG_SB_TRACK="#1e293b",
                LOG_SB_THUMB="#475569",
                LOG_CLR_BG="#1e293b",
                LOG_CLR_FG="#cbd5e1",
                LOG_CLR_HOVER="#334155",
                LOG_CLR_BD="#334155",
                HERO="#0f172a",
                HERO_TITLE="#f8fafc",
                HERO_SUB="#9fb2d4",
                HERO_LINE="#1e293b",
                HERO_VER_BG="#1a2946",
                HERO_VER_BD="#31466d",
                HERO_VER_FG="#cbd5e1",
                HERO_SUM_BG="#16233d",
                HERO_SUM_BD="#283a5e",
                HERO_SUM_FG="#cbd5e1",
                HERO_REF_BG="#172540",
                HERO_REF_FG="#e2e8f0",
                HERO_REF_HOVER="#233457",
                HERO_REF_BD="#2e4268",
                HERO_REF_DIS="#7f93bb",
                PATH_BG="#101829",
                PATH_BD="#243147",
                PATH_FG="#cbd5e1",
                CHIP_BG="#1e293b",
                CHIP_BD="#334155",
                CHIP_FG="#cbd5e1",
                VER_BG="#172554",
                VER_BD="#1e3a8a",
                VER_FG="#93c5fd",
                LOCK_BG="#451a03",
                LOCK_BD="#78350f",
                LOCK_FG="#fcd34d",
                DIV="#243147",
                GHOST_BG="#1e293b",
                GHOST_FG="#cbd5e1",
                GHOST_HOVER="#293548",
                GHOST_BD="#334155",
                SEC_BG="#172033",
                SEC_FG="#e2e8f0",
                SEC_HOVER="#233049",
                SEC_BD="#334155",
                DIS_BG="#1e293b",
                DIS_BD="#293548",
                DETAIL="#cbd5e1",
                OK_BTN_BG="#064e3b",
                OK_BTN_FG="#6ee7b7",
                OK_BTN_BD="#047857",
                INPUT_BG="#0f172a",
                INPUT_FG="#f1f5f9",
                INPUT_BD="#334155",
                DARK=True,
            )
        return dict(
            BG="#f3f6fa",
            CARD="#ffffff",
            BORDER="#e2e8f0",
            SHADOW="#d8e0ec",
            TEXT="#0f172a",
            SUB="#64748b",
            MUTED="#94a3b8",
            PRIMARY="#2563eb",
            PRIMARY_HOVER="#1d4ed8",
            DANGER="#e11d48",
            OK="#059669",
            WARN="#d97706",
            GRAY="#94a3b8",
            LOG_BG="#f8fafc",
            LOG_FG="#334155",
            LOG_HEAD="#f1f5f9",
            LOG_BD="#e2e8f0",
            LOG_TITLE="#0f172a",
            LOG_SB_TRACK="#e2e8f0",
            LOG_SB_THUMB="#94a3b8",
            LOG_CLR_BG="#ffffff",
            LOG_CLR_FG="#475569",
            LOG_CLR_HOVER="#e2e8f0",
            LOG_CLR_BD="#cbd5e1",
            HERO="#eef5fe",
            HERO_TITLE="#0f172a",
            HERO_SUB="#475569",
            HERO_LINE="#dbe4f0",
            HERO_VER_BG="#ffffff",
            HERO_VER_BD="#cbd5e1",
            HERO_VER_FG="#1d4ed8",
            HERO_SUM_BG="#ffffff",
            HERO_SUM_BD="#d8e2ee",
            HERO_SUM_FG="#334155",
            HERO_REF_BG="#ffffff",
            HERO_REF_FG="#334155",
            HERO_REF_HOVER="#f1f5f9",
            HERO_REF_BD="#cbd5e1",
            HERO_REF_DIS="#94a3b8",
            PATH_BG="#f8fafc",
            PATH_BD="#eaedf3",
            PATH_FG="#334155",
            CHIP_BG="#f1f5f9",
            CHIP_BD="#e6ebf2",
            CHIP_FG="#475569",
            VER_BG="#eff6ff",
            VER_BD="#dbeafe",
            VER_FG="#1d4ed8",
            LOCK_BG="#fffbeb",
            LOCK_BD="#fde68a",
            LOCK_FG="#b45309",
            DIV="#eef2f6",
            GHOST_BG="#f8fafc",
            GHOST_FG="#475569",
            GHOST_HOVER="#eef2f7",
            GHOST_BD="#e2e8f0",
            SEC_BG="#ffffff",
            SEC_FG="#334155",
            SEC_HOVER="#f1f5f9",
            SEC_BD="#d8e1ec",
            DIS_BG="#f1f5f9",
            DIS_BD="#e2e8f0",
            DETAIL="#475569",
            OK_BTN_BG="#ecfdf5",
            OK_BTN_FG="#047857",
            OK_BTN_BD="#a7f3d0",
            INPUT_BG="#ffffff",
            INPUT_FG="#0f172a",
            INPUT_BD="#cbd5e1",
            DARK=False,
        )

    _theme_pref = (os.environ.get("AGYFIX_THEME") or str(_cfg0.get("theme") or "light")).strip().lower()
    if _theme_pref not in SUPPORTED_THEMES:
        _theme_pref = "light"
    _PAL = _build_palette(resolve_theme(_theme_pref))

    BG = _PAL["BG"]
    CARD = _PAL["CARD"]
    BORDER = _PAL["BORDER"]
    SHADOW = _PAL["SHADOW"]
    TEXT = _PAL["TEXT"]
    SUB = _PAL["SUB"]
    MUTED = _PAL["MUTED"]
    PRIMARY = _PAL["PRIMARY"]
    PRIMARY_HOVER = _PAL["PRIMARY_HOVER"]
    DANGER = _PAL["DANGER"]
    OK = _PAL["OK"]
    WARN = _PAL["WARN"]
    GRAY = _PAL["GRAY"]
    LOG_BG = _PAL["LOG_BG"]
    LOG_FG = _PAL["LOG_FG"]
    HERO = _PAL["HERO"]

    def _apply_palette_globals(pref: str) -> None:
        nonlocal BG, CARD, BORDER, SHADOW, TEXT, SUB, MUTED, PRIMARY, PRIMARY_HOVER
        nonlocal DANGER, OK, WARN, GRAY, LOG_BG, LOG_FG, HERO, _PAL
        _PAL = _build_palette(resolve_theme(pref))
        BG = _PAL["BG"]
        CARD = _PAL["CARD"]
        BORDER = _PAL["BORDER"]
        SHADOW = _PAL["SHADOW"]
        TEXT = _PAL["TEXT"]
        SUB = _PAL["SUB"]
        MUTED = _PAL["MUTED"]
        PRIMARY = _PAL["PRIMARY"]
        PRIMARY_HOVER = _PAL["PRIMARY_HOVER"]
        DANGER = _PAL["DANGER"]
        OK = _PAL["OK"]
        WARN = _PAL["WARN"]
        GRAY = _PAL["GRAY"]
        LOG_BG = _PAL["LOG_BG"]
        LOG_FG = _PAL["LOG_FG"]
        HERO = _PAL["HERO"]

    FONT = "Microsoft YaHei UI"
    MONO = "Consolas"

    def _status_style():
        if _PAL["DARK"]:
            return {
                "patched": (tr("status_patched"), "#064e3b", "#6ee7b7", "#10b981"),
                "unpatched": (tr("status_unpatched"), "#451a03", "#fcd34d", "#f59e0b"),
                "unknown": (tr("status_unknown"), "#4c0519", "#fda4af", "#f43f5e"),
                "missing": (tr("status_missing"), "#1e293b", "#94a3b8", "#475569"),
                "error": (tr("status_error"), "#4c0519", "#fda4af", "#f43f5e"),
                "busy": (tr("status_busy"), "#1e1b4b", "#a5b4fc", "#818cf8"),
            }
        return {
            # status: (badge text, badge bg, badge fg, accent)
            "patched": (tr("status_patched"), "#ecfdf5", "#047857", "#10b981"),
            "unpatched": (tr("status_unpatched"), "#fffbeb", "#b45309", "#f59e0b"),
            "unknown": (tr("status_unknown"), "#fff1f2", "#be123c", "#f43f5e"),
            "missing": (tr("status_missing"), "#f1f5f9", "#475569", "#cbd5e1"),
            "error": (tr("status_error"), "#fff1f2", "#be123c", "#f43f5e"),
            "busy": (tr("status_busy"), "#eef2ff", "#4338ca", "#6366f1"),
        }

    def _status_outline(status: str) -> str:
        if _PAL["DARK"]:
            return {
                "patched": "#047857",
                "unpatched": "#78350f",
                "unknown": "#881337",
                "missing": "#334155",
                "error": "#881337",
                "busy": "#3730a3",
            }.get(status, "#334155")
        return {
            "patched": "#a7f3d0",
            "unpatched": "#fde68a",
            "unknown": "#fecdd3",
            "missing": "#e2e8f0",
            "error": "#fecdd3",
            "busy": "#c7d2fe",
        }.get(status, "#e2e8f0")

    def _status_name(s: str) -> str:
        return tr("st_" + s) if s in ("patched", "unpatched", "unknown", "missing", "error") else s

    root = tk.Tk()
    root.title(tr("app_title"))
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AGYFix.Antigravity.Patcher." + APP_VERSION.replace(".", ""))
        except Exception:
            pass
    _res_base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    _assets_dir = os.path.join(os.path.dirname(_res_base), "assets")

    def _find_res(name: str) -> str:
        for d in (_res_base, _assets_dir):
            p = os.path.join(d, name)
            if os.path.isfile(p):
                return p
        return ""

    try:
        _ico = _find_res("agyfix.ico")
        if _ico:
            root.iconbitmap(default=_ico)
    except Exception:
        pass
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    # ---- 高 DPI / 分辨率适配：所有像素尺寸按系统 DPI 缩放 ----
    try:
        _dpi = float(root.winfo_fpixels("1i"))
    except Exception:
        _dpi = 96.0
    global UI_SCALE
    UI_SCALE = max(1.0, min(2.5, _dpi / 96.0))
    _S = UI_SCALE

    def px(v: float) -> int:
        return int(round(v * _S))

    # 目标窗口按逻辑尺寸 1180x960 缩放，同时永远不超过屏幕可用范围
    _avail_w = max(px(640), sw - px(40))
    _avail_h = max(px(520), sh - px(110))
    _win_w = min(px(1180), _avail_w)
    _win_h = min(px(960), _avail_h)
    _win_x = max(0, (sw - _win_w) // 2)
    _win_y = max(0, (sh - _win_h) // 3)
    _force_size = (os.environ.get("AGYFIX_WIN_SIZE") or "").strip().lower()
    if _force_size and "x" in _force_size:
        try:
            _fw, _fh = _force_size.split("x", 1)
            _win_w = min(sw, max(px(480), int(_fw)))
            _win_h = min(sh, max(px(360), int(_fh)))
            _win_x = max(0, (sw - _win_w) // 2)
            _win_y = max(0, (sh - _win_h) // 3)
        except Exception:
            pass
    _win_x = max(0, (sw - _win_w) // 2)
    _win_y = max(0, (sh - _win_h) // 3)
    # 记住窗口大小与位置（未强制指定 AGYFIX_WIN_SIZE 且非静默测试时生效）
    if (
        not _force_size
        and bool(_cfg0.get("remember_window", True))
        and os.environ.get("AGYFIX_SELFTEST") != "1"
    ):
        _saved_g = str(_cfg0.get("win_geom") or "")
        _gm = re.match(r"^(\d+)x(\d+)\+(-?\d+)\+(-?\d+)$", _saved_g)
        if _gm:
            try:
                _gw, _gh, _gx, _gy = map(int, _gm.groups())
                _gw = max(px(640), min(sw, _gw))
                _gh = max(px(460), min(sh, _gh))
                if -50 <= _gx <= sw - px(120) and -20 <= _gy <= sh - px(100):
                    _win_w, _win_h, _win_x, _win_y = _gw, _gh, _gx, _gy
            except Exception:
                pass
    _silent_selftest = os.environ.get("AGYFIX_SELFTEST") == "1" and not os.environ.get("AGYFIX_SHOT")
    if _silent_selftest:
        _win_x, _win_y = -20000, -20000
        try:
            root.attributes("-alpha", 0.0)
        except Exception:
            pass
    root.geometry(f"{_win_w}x{_win_h}+{_win_x}+{_win_y}")
    root.minsize(min(px(900), max(px(640), sw - px(30))), min(px(600), max(px(460), sh - px(90))))
    root.configure(bg=BG)

    def _on_root_close():
        try:
            if bool(state["cfg"].get("remember_window", True)) and os.environ.get("AGYFIX_SELFTEST") != "1":
                cfg = load_config()
                cfg["win_geom"] = root.geometry()
                save_config(cfg)
        except Exception:
            pass
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", _on_root_close)

    self_q: "queue.Queue[Callable[[], None]]" = queue.Queue()
    state = {
        "busy": False,
        "cfg": _cfg0,
        "analyses": {},
        "paths": {t.key: resolve_path(t, _cfg0) for t in TARGETS},
        "widgets": {},
        "net_result": None,
        "log_history": [],
    }
    W: dict = {}  # 当前界面的控件注册表（切换语言时整体重建）

    def drain() -> None:
        try:
            while True:
                fn = self_q.get_nowait()
                try:
                    fn()
                except Exception:
                    traceback.print_exc()
        except queue.Empty:
            pass
        root.after(50, drain)

    def flat_btn(
        parent,
        text,
        cmd,
        primary=False,
        danger=False,
        width=12,
        bg=None,
        fg=None,
        hover=None,
        outline="",
        padx=15,
        pady=7,
        font=None,
        disabled_fg=None,
    ):
        return PillButton(
            parent,
            text=text,
            command=cmd,
            primary=primary,
            danger=danger,
            width=width,
            font=font or (FONT, 9),
            padx=padx,
            pady=pady,
            bg=bg,
            fg=fg,
            hover=hover,
            disabled_fg=disabled_fg,
            outline=outline,
        )

    def _icon_style(kind: str):
        if _PAL["DARK"]:
            return {
                "manager": ("#172554", "#60a5fa", "#1e3a8a"),
                "agy": ("#052e16", "#34d399", "#065f46"),
                "ide": ("#2e1065", "#a78bfa", "#4c1d95"),
                "vscode": ("#1e1b4b", "#818cf8", "#3730a3"),
            }.get(kind, ("#172554", "#60a5fa", "#1e3a8a"))
        return {
            "manager": ("#eff6ff", "#2563eb", "#dbeafe"),
            "agy": ("#ecfdf5", "#059669", "#d1fae5"),
            "ide": ("#f5f3ff", "#7c3aed", "#ede9fe"),
            "vscode": ("#eef2ff", "#4f46e5", "#e0e7ff"),
        }.get(kind, ("#eff6ff", "#2563eb", "#dbeafe"))

    def _draw_target_icon(cv, kind: str) -> None:
        tile_bg, ink, tile_bd = _icon_style(kind)
        s = float(UI_SCALE)
        lw = max(1, int(round(2 * s)))

        def q(v: float) -> float:
            return v * s

        sz = px(40)
        photo = _pil_round_rect_photo(sz, sz, px(11), tile_bg, CARD, tile_bd, 1)
        if photo is not None:
            cv._icon_bg_ref = photo  # type: ignore[attr-defined]
            cv.create_image(0, 0, image=photo, anchor="nw")
        else:
            _round_rect(cv, q(1), q(1), q(39), q(39), q(11), fill=tile_bg, outline=tile_bd, width=1)
        if kind == "manager":
            cv.create_rectangle(q(12), q(12), q(28), q(28), outline=ink, width=lw)
            cv.create_rectangle(q(17), q(17), q(23), q(23), fill=ink, outline="")
            for k in (14, 20, 26):
                cv.create_line(q(9), q(k), q(12), q(k), fill=ink, width=lw)
                cv.create_line(q(28), q(k), q(31), q(k), fill=ink, width=lw)
                cv.create_line(q(k), q(9), q(k), q(12), fill=ink, width=lw)
                cv.create_line(q(k), q(28), q(k), q(31), fill=ink, width=lw)
        elif kind == "agy":
            cv.create_rectangle(q(9), q(11), q(31), q(29), outline=ink, width=lw)
            cv.create_line(q(13), q(16), q(18), q(20), fill=ink, width=lw)
            cv.create_line(q(18), q(20), q(13), q(24), fill=ink, width=lw)
            cv.create_line(q(20), q(24), q(26), q(24), fill=ink, width=lw)
        elif kind == "ide":
            cv.create_line(q(16), q(13), q(10), q(20), fill=ink, width=lw)
            cv.create_line(q(10), q(20), q(16), q(27), fill=ink, width=lw)
            cv.create_line(q(24), q(13), q(30), q(20), fill=ink, width=lw)
            cv.create_line(q(30), q(20), q(24), q(27), fill=ink, width=lw)
            cv.create_line(q(22), q(11), q(18), q(29), fill=ink, width=lw)
        else:
            cv.create_rectangle(q(11), q(11), q(19), q(19), outline=ink, width=lw)
            cv.create_rectangle(q(21), q(11), q(29), q(19), fill=ink, outline="")
            cv.create_rectangle(q(11), q(21), q(19), q(29), fill=ink, outline="")
            cv.create_rectangle(q(21), q(21), q(29), q(29), outline=ink, width=lw)

    def build_card(t: Target, idx: int):
        shell = tk.Frame(W["cards"], bg=SHADOW)
        _r, _c = divmod(idx, 2)
        shell.grid(row=_r, column=_c, sticky="nsew", padx=(0 if _c == 0 else px(7), px(7) if _c == 0 else 0), pady=(0, px(12)))
        card = tk.Frame(shell, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        card.pack(fill="both", expand=True, pady=(0, 1))
        accent = tk.Frame(card, bg="#cbd5e1", height=px(3))
        accent.pack(side="top", fill="x")

        inner = tk.Frame(card, bg=CARD)
        inner.pack(side="top", fill="both", expand=True, padx=px(16), pady=(px(12), px(12)))

        row1 = tk.Frame(inner, bg=CARD)
        row1.pack(fill="x")
        icon = tk.Canvas(row1, width=px(40), height=px(40), bg=CARD, highlightthickness=0)
        icon.pack(side="left")
        _draw_target_icon(icon, t.kind)

        title_box = tk.Frame(row1, bg=CARD)
        title_box.pack(side="left", padx=(px(11), 0))
        tk.Label(title_box, text=target_title(t), font=(FONT, 11, "bold"), fg=TEXT, bg=CARD, anchor="w", justify="left").pack(anchor="w")
        tk.Label(
            title_box,
            text=target_subtitle(t),
            font=(FONT, 8),
            fg=SUB,
            bg=CARD,
            anchor="w",
            justify="left",
            wraplength=px(260),
        ).pack(anchor="w", pady=(px(1), 0))

        badge = PillLabel(row1, text=tr("status_busy"), bg=_status_style()["busy"][1], fg=_status_style()["busy"][2], outline=_status_outline("busy"), font=(FONT, 8, "bold"), padx=11, pady=4)
        badge.pack(side="right")

        path_row = tk.Frame(inner, bg=_PAL["PATH_BG"], highlightthickness=1, highlightbackground=_PAL["PATH_BD"])
        path_row.pack(fill="x", pady=(px(10), 0))
        tk.Label(path_row, text=tr("path_label"), font=(FONT, 8), fg=MUTED, bg=_PAL["PATH_BG"]).pack(side="left", padx=(px(10), px(6)), pady=px(4))
        path_lbl = tk.Label(path_row, text="", font=(MONO, 8), fg=_PAL["PATH_FG"], bg=_PAL["PATH_BG"], anchor="w")
        path_lbl.pack(side="left", fill="x", expand=True, pady=px(4))

        chips = tk.Frame(inner, bg=CARD)
        chips.pack(fill="x", pady=(px(9), 0))

        def _chip(text, fg=None, bg=None, bd=None):
            return tk.Label(
                chips,
                text=text,
                font=(FONT, 8),
                fg=fg or _PAL["CHIP_FG"],
                bg=bg or _PAL["CHIP_BG"],
                padx=px(8),
                pady=px(2),
                highlightthickness=1,
                highlightbackground=bd or _PAL["CHIP_BD"],
            )

        ver_chip = _chip(tr("chip_ver_dash"), fg=_PAL["VER_FG"], bg=_PAL["VER_BG"], bd=_PAL["VER_BD"])
        size_chip = _chip(tr("chip_size_dash"))
        time_chip = _chip(tr("chip_time_dash"))
        lock_chip = _chip(tr("chip_lock"), fg=_PAL["LOCK_FG"], bg=_PAL["LOCK_BG"], bd=_PAL["LOCK_BD"])
        _chip_state = {"show_lock": False, "key": None}

        def _layout_chips(_e=None, force: bool = False):
            try:
                avail = chips.winfo_width()
                if avail <= 1:
                    avail = px(432)
                items = [ver_chip, size_chip, time_chip]
                if _chip_state["show_lock"]:
                    items.append(lock_chip)
                gap = px(6)
                vgap = px(4)
                widths = [max(1, it.winfo_reqwidth()) for it in items]
                key = (avail, tuple(widths), _chip_state["show_lock"])
                if not force and key == _chip_state["key"]:
                    return
                _chip_state["key"] = key
                for it in (ver_chip, size_chip, time_chip, lock_chip):
                    it.grid_forget()
                r = c = used = 0
                for it, cw in zip(items, widths):
                    if c > 0 and used + gap + cw > avail:
                        r += 1
                        c = 0
                        used = 0
                    it.grid(row=r, column=c, sticky="w", padx=(0, gap), pady=(vgap if r > 0 else 0, 0))
                    used = cw if c == 0 else used + gap + cw
                    c += 1
            except Exception:
                pass

        chips.bind("<Configure>", lambda e: _layout_chips())
        _layout_chips(force=True)

        detail_lbl = tk.Label(inner, text=tr("scanning"), font=(FONT, 9), fg=_PAL["DETAIL"], bg=CARD, anchor="w", justify="left", wraplength=px(432))
        detail_lbl.pack(fill="x", pady=(px(7), 0))

        tk.Frame(inner, bg=_PAL["DIV"], height=1).pack(fill="x", pady=(px(10), px(9)))

        actions = tk.Frame(inner, bg=CARD)
        actions.pack(fill="x")
        actions.grid_columnconfigure(2, weight=1)

        ghost = dict(bg=_PAL["GHOST_BG"], fg=_PAL["GHOST_FG"], hover=_PAL["GHOST_HOVER"], outline=_PAL["GHOST_BD"], padx=11, pady=5)
        btn_browse = flat_btn(actions, tr("btn_browse"), lambda k=t.key: browse(k), width=0, **ghost)
        btn_browse.grid(row=0, column=0, sticky="w")
        btn_open = flat_btn(actions, tr("btn_open_dir"), lambda k=t.key: open_dir(k), width=0, **ghost)
        btn_open.grid(row=0, column=1, sticky="w", padx=(px(7), 0))
        btn_patch = flat_btn(
            actions,
            tr("btn_fix_now"),
            lambda k=t.key: patch_one(k),
            primary=True,
            width=0,
            padx=14,
            pady=5,
            font=(FONT, 9, "bold"),
        )
        btn_patch.grid(row=0, column=4, sticky="e")
        btn_restore = flat_btn(actions, tr("btn_restore"), lambda k=t.key: restore_one(k), width=0, bg=_PAL["SEC_BG"], fg=_PAL["SEC_FG"], hover=_PAL["SEC_HOVER"], outline=_PAL["SEC_BD"], disabled_fg=GRAY, padx=12, pady=5)
        btn_restore.grid(row=0, column=3, sticky="e", padx=(0, px(7)))

        _fit_state = {"wrap": 0}

        def _fit_card(_e=None):
            try:
                w = inner.winfo_width()
                if w > px(80):
                    nw = max(px(120), w - px(2))
                    if abs(nw - _fit_state["wrap"]) >= 2:
                        _fit_state["wrap"] = nw
                        detail_lbl.configure(wraplength=nw)
            except Exception:
                pass

        inner.bind("<Configure>", _fit_card)

        # 操作按钮行：宽度不足（高 DPI / 窄窗口 / 英文长文案）时自动折成两行，避免文字被裁掉
        _act_state = {"two": False}

        def _layout_actions(_e=None):
            try:
                aw = actions.winfo_width()
                if aw <= 1:
                    return
                need = (
                    btn_browse.winfo_reqwidth()
                    + px(8)
                    + btn_open.winfo_reqwidth()
                    + px(8)
                    + btn_restore.winfo_reqwidth()
                    + px(8)
                    + btn_patch.winfo_reqwidth()
                )
                two = aw < need
                if two == _act_state["two"]:
                    return
                _act_state["two"] = two
                if two:
                    btn_restore.grid_configure(row=1, column=0, columnspan=2, sticky="w", padx=0, pady=(px(7), 0))
                else:
                    btn_restore.grid_configure(row=0, column=3, columnspan=1, sticky="e", padx=(0, px(8)), pady=0)
            except Exception:
                pass

        actions.bind("<Configure>", _layout_actions)

        state["widgets"][t.key] = {
            "accent": accent,
            "badge": badge,
            "path": path_lbl,
            "ver": ver_chip,
            "size": size_chip,
            "time": time_chip,
            "lock": lock_chip,
            "chip_state": _chip_state,
            "layout_chips": _layout_chips,
            "detail": detail_lbl,
            "patch": btn_patch,
            "restore": btn_restore,
            "browse": btn_browse,
            "open": btn_open,
        }

    def _fit_text(text: str, font_spec, avail: int) -> str:
        """把文本裁到可用像素宽度内，超出部分用省略号收尾。"""
        if avail <= px(40):
            return ""
        try:
            f = tkfont.Font(font=font_spec)
        except Exception:
            return text
        if f.measure(text) <= avail:
            return text
        ell = "…"
        if f.measure(ell) > avail:
            return ""
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if f.measure(text[:mid] + ell) <= avail:
                lo = mid
            else:
                hi = mid - 1
        return text[:lo] + ell if lo > 0 else ""

    def _layout_hero(_e=None):
        try:
            hero = W.get("hero")
            if hero is None:
                return
            w = max(hero.winfo_width(), px(640))
            h = px(108)
            _full_sum = W.get("summary_full") or hero.itemcget(W["summary_item"], "text")
            _sum_dot_col = W.get("summary_dot_color") or "#60a5fa"
            bw = W["btn_all"].winfo_reqwidth()
            rw = W["btn_refresh"].winfo_reqwidth()
            tb = hero.bbox("hero_title")
            _hkey = (w, h, _full_sum, _sum_dot_col, bw, rw, tb, _PAL["DARK"])
            if _hkey == W.get("_hero_key"):
                return
            W["_hero_key"] = _hkey

            _bg_key = (w, h, _PAL["DARK"])
            if _bg_key != W.get("_hero_bg_key"):
                W["_hero_bg_key"] = _bg_key
                hero.delete("deco")
                bg_photo = _pil_hero_bg_photo(w, h, dark=bool(_PAL["DARK"]))
                if bg_photo is not None:
                    W["hero_bg_photo"] = bg_photo
                    hero.create_image(0, 0, image=bg_photo, anchor="nw", tags="deco")
                else:
                    hero.create_line(0, h - 1, w, h - 1, fill=_PAL["HERO_LINE"], tags="deco")
                hero.tag_lower("deco")

            hero.coords(W["win_all"], w - px(24), px(42))
            hero.coords(W["win_ref"], w - px(24) - bw - px(10), px(42))
            hero.coords(W["summary_item"], w - px(34), px(82))
            # 副标题/汇总文字不得被右侧按钮压住：按可用宽度裁剪
            left = px(80)
            right_edge = w - px(24) - bw - px(10) - rw - px(16)
            avail = right_edge - left
            sub_item = W.get("hero_sub_item")
            if sub_item is not None:
                full = W.get("hero_sub_text", "")
                shown = _fit_text(full, (FONT, 9), avail)
                if hero.itemcget(sub_item, "text") != shown:
                    hero.itemconfigure(sub_item, text=shown)
            try:
                _sum_avail = w - px(80)
                _shown_sum = _fit_text(_full_sum, (FONT, 8), _sum_avail)
                if hero.itemcget(W["summary_item"], "text") != _shown_sum:
                    hero.itemconfigure(W["summary_item"], text=_shown_sum)
            except Exception:
                pass
            # 为汇总文字绘制圆角底胶囊与状态指示点
            hero.delete("summary_bg")
            sb = hero.bbox(W["summary_item"])
            if sb:
                _dot_r = px(3)
                sx1, sy1, sx2, sy2 = sb[0] - px(18), sb[1] - px(4), sb[2] + px(11), sb[3] + px(4)
                _round_rect(hero, sx1, sy1, sx2, sy2, (sy2 - sy1) / 2.0, fill=_PAL["HERO_SUM_BG"], outline=_PAL["HERO_SUM_BD"], width=1, tags="summary_bg")
                _dcx = sx1 + px(10)
                _dcy = (sy1 + sy2) / 2.0
                hero.create_oval(_dcx - _dot_r, _dcy - _dot_r, _dcx + _dot_r, _dcy + _dot_r, fill=_sum_dot_col, outline="", tags="summary_bg")
                hero.tag_lower("summary_bg", W["summary_item"])
            # 版本胶囊紧跟主标题
            if tb and W.get("ver_pill_item") is not None:
                hero.delete("ver_pill_bg")
                vx = tb[2] + px(10)
                vy = (tb[1] + tb[3]) / 2.0
                hero.coords(W["ver_pill_item"], vx + px(8), vy)
                vb = hero.bbox(W["ver_pill_item"])
                if vb:
                    _round_rect(
                        hero,
                        vb[0] - px(8),
                        vb[1] - px(2),
                        vb[2] + px(8),
                        vb[3] + px(2),
                        px(8),
                        fill=_PAL["HERO_VER_BG"],
                        outline=_PAL["HERO_VER_BD"],
                        width=1,
                        tags="ver_pill_bg",
                    )
                    hero.tag_lower("ver_pill_bg", W["ver_pill_item"])
        except Exception:
            pass

    def _on_key(e):
        lt = W.get("log_text")
        if lt is None:
            return "break"
        if (e.state & 0x4) and e.keysym.lower() in ("c", "insert", "a"):
            if e.keysym.lower() == "a":
                lt.tag_add("sel", "1.0", "end")
                return "break"
            return None
        if e.keysym in ("Up", "Down", "Left", "Right", "Prior", "Next", "Home", "End"):
            return None
        return "break"

    def _on_mousewheel(e):
        """滚轮路由：设置弹窗打开且鼠标在弹窗内时滚动设置弹窗；主窗口时跳过文本框。"""
        try:
            top = e.widget.winfo_toplevel()
        except Exception:
            top = root
        dlg_cv = W.get("_active_dlg_scroll")
        if dlg_cv is not None and top != root:
            try:
                if dlg_cv.winfo_exists():
                    step = -1 if e.delta > 0 else 1
                    n = max(1, int(round(abs(e.delta) / 120.0)))
                    dlg_cv.yview_scroll(step * n, "units")
                    return "break"
            except Exception:
                return None
        if top != root:
            return None
        cv = W.get("scroll_canvas")
        if cv is None or not W.get("scroll_need"):
            return None
        try:
            w = root.winfo_containing(e.x_root, e.y_root)
        except Exception:
            w = None
        if isinstance(w, tk.Text):
            return None
        try:
            step = -1 if e.delta > 0 else 1
            n = max(1, int(round(abs(e.delta) / 120.0)))
            cv.yview_scroll(step * n, "units")
            return "break"
        except Exception:
            return None

    def build_ui():
        """按当前语言重新构建全部界面控件。"""
        for child in root.winfo_children():
            try:
                child.destroy()
            except Exception:
                pass
        state["widgets"] = {}
        W.clear()

        # ---- 顶部 Hero ----
        hero = tk.Canvas(root, height=px(108), bg=HERO, highlightthickness=0)
        hero.pack(fill="x", side="top")
        W["hero"] = hero

        _hero_logo = None
        try:
            _logo_png = ""
            for _cand in ("agyfix_512.png", "agyfix_256.png", "agyfix_40.png"):
                _p = _find_res(_cand)
                if _p:
                    _logo_png = _p
                    break
            if _logo_png:
                _logo_size = px(44)
                try:
                    from PIL import Image, ImageTk

                    _im = Image.open(_logo_png).convert("RGBA")
                    if _logo_size > 0 and _logo_size != _im.width:
                        _im = _im.resize((_logo_size, _logo_size), Image.LANCZOS)
                    _hero_logo = ImageTk.PhotoImage(_im)
                except Exception:
                    _hero_logo = tk.PhotoImage(file=_logo_png)
                hero.create_image(px(46), px(52), image=_hero_logo, anchor="center")
                W["hero_logo"] = _hero_logo
        except Exception:
            _hero_logo = None
        if _hero_logo is None:
            _round_rect(hero, px(24), px(30), px(68), px(74), px(12), fill="#2563eb")
            hero.create_text(px(46), px(52), text="AG", fill="#ffffff", font=(FONT, 12, "bold"))
        hero.create_text(px(80), px(39), text="AGY Fix", anchor="w", fill=_PAL["HERO_TITLE"], font=(FONT, 19, "bold"), tags="hero_title")
        W["ver_pill_item"] = hero.create_text(px(195), px(39), text=f"v{APP_VERSION}", anchor="w", fill=_PAL["HERO_VER_FG"], font=(MONO, 8, "bold"))
        W["hero_sub_item"] = hero.create_text(
            px(80), px(68), text=tr("hero_sub"), anchor="w", fill=_PAL["HERO_SUB"], font=(FONT, 9), tags="hero_sub"
        )
        W["hero_sub_text"] = tr("hero_sub")

        btn_all = flat_btn(
            hero,
            tr("btn_fix_all"),
            lambda: patch_all(),
            primary=True,
            width=14,
            bg="#2563eb",
            fg="#ffffff",
            hover="#3b82f6",
            outline="#3b82f6",
            padx=18,
            pady=7,
            font=(FONT, 9, "bold"),
            disabled_fg="#93b4ee",
        )
        btn_refresh = flat_btn(
            hero,
            tr("btn_refresh"),
            lambda: refresh_all(),
            width=10,
            bg=_PAL["HERO_REF_BG"],
            fg=_PAL["HERO_REF_FG"],
            hover=_PAL["HERO_REF_HOVER"],
            outline=_PAL["HERO_REF_BD"],
            padx=15,
            pady=7,
            font=(FONT, 9),
            disabled_fg=_PAL["HERO_REF_DIS"],
        )
        W["btn_all"] = btn_all
        W["btn_refresh"] = btn_refresh
        W["win_all"] = hero.create_window(0, px(42), window=btn_all, anchor="e")
        W["win_ref"] = hero.create_window(0, px(42), window=btn_refresh, anchor="e")
        W["summary_item"] = hero.create_text(0, px(82), text=tr("detecting"), anchor="e", fill=_PAL["HERO_SUM_FG"], font=(FONT, 8))
        hero.bind("<Configure>", _layout_hero)

        # ---- 页脚（先占底部） ----
        tk.Label(
            root,
            text=tr("footer", ver=APP_VERSION),
            font=(FONT, 8),
            fg=MUTED,
            bg=BG,
        ).pack(side="bottom", pady=(0, px(8)))

        # ---- 主体（可滚动区域：屏幕/窗口偏小时也能看到全部文字） ----
        scroll_wrap = tk.Frame(root, bg=BG)
        scroll_wrap.pack(fill="both", expand=True)
        scroll_canvas = tk.Canvas(scroll_wrap, bg=BG, highlightthickness=0, bd=0)
        scroll_sb = _SlimSB(scroll_wrap, command=scroll_canvas.yview, bg=BG, track=_PAL["DIV"], thumb=MUTED)
        scroll_canvas.configure(yscrollcommand=scroll_sb.set)
        scroll_canvas.pack(side="left", fill="both", expand=True)
        body = tk.Frame(scroll_canvas, bg=BG)
        _scroll_win = scroll_canvas.create_window((0, 0), window=body, anchor="nw")
        W["scroll_wrap"] = scroll_wrap
        W["scroll_canvas"] = scroll_canvas
        W["scroll_sb"] = scroll_sb
        W["scroll_body"] = body
        W["scroll_win"] = _scroll_win
        W["scroll_need"] = False
        W["_scroll_key"] = None

        def _sync_scroll(_e=None):
            try:
                cv = W.get("scroll_canvas")
                bd = W.get("scroll_body")
                wid = W.get("scroll_win")
                sb = W.get("scroll_sb")
                if cv is None or bd is None or wid is None or sb is None:
                    return
                cw = cv.winfo_width()
                ch = cv.winfo_height()
                if cw < 20 or ch < 20:
                    return
                req = bd.winfo_reqheight()
                key = (cw, ch, req)
                if W.get("_scroll_key") == key:
                    return
                W["_scroll_key"] = key
                cv.itemconfigure(wid, width=cw)
                need_h = max(req, ch)
                cv.itemconfigure(wid, height=need_h)
                cv.configure(scrollregion=(0, 0, cw, need_h))
                overflow = need_h > ch + 1
                W["scroll_need"] = overflow
                if overflow:
                    if not sb.winfo_ismapped():
                        sb.pack(side="right", fill="y", before=cv)
                else:
                    if sb.winfo_ismapped():
                        sb.pack_forget()
                    cv.yview_moveto(0.0)
            except Exception:
                pass

        scroll_canvas.bind("<Configure>", _sync_scroll)
        body.bind("<Configure>", _sync_scroll)
        W["_sync_scroll"] = _sync_scroll
        W["_layout_hero"] = _layout_hero

        content = tk.Frame(body, bg=BG)
        content.pack(fill="both", expand=True, padx=px(22), pady=(px(14), px(6)))

        cards = tk.Frame(content, bg=BG)
        cards.pack(fill="x", pady=(0, px(2)))
        cards.grid_columnconfigure(0, weight=1, uniform="cardcol")
        cards.grid_columnconfigure(1, weight=1, uniform="cardcol")
        W["cards"] = cards

        for _i, _t in enumerate(TARGETS):
            build_card(_t, _i)

        # ---- 工具栏（白底卡片条：网络诊断 / 复制诊断 / 免责声明 / 设置 + 进度） ----
        utility_shell = tk.Frame(content, bg=SHADOW)
        utility_shell.pack(fill="x", pady=(0, px(12)))
        utility = tk.Frame(utility_shell, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        utility.pack(fill="x", pady=(0, 1))
        utility_in = tk.Frame(utility, bg=CARD)
        utility_in.pack(fill="x", padx=px(12), pady=px(8))
        W["utility"] = utility_in

        u_style = dict(bg=_PAL["GHOST_BG"], fg=_PAL["GHOST_FG"], hover=_PAL["GHOST_HOVER"], outline=_PAL["GHOST_BD"], padx=12, pady=5)
        flat_btn(utility_in, tr("btn_net"), lambda: net_check(), width=0, **u_style).pack(side="left")
        flat_btn(utility_in, tr("btn_copy_diag"), lambda: copy_diag(), width=0, **u_style).pack(side="left", padx=(px(7), 0))
        btn_restore_all = flat_btn(utility_in, tr("btn_restore_all"), lambda: restore_all(), width=0, disabled_fg=GRAY, **u_style)
        btn_restore_all.pack(side="left", padx=(px(7), 0))
        W["btn_restore_all"] = btn_restore_all
        flat_btn(utility_in, tr("btn_disclaimer"), lambda: show_disclaimer(), width=0, **u_style).pack(side="left", padx=(px(7), 0))
        flat_btn(utility_in, tr("btn_settings"), lambda: open_settings(), width=0, **u_style).pack(side="left", padx=(px(7), 0))

        # 固定占位状态区（绝不动态 pack/pack_forget，彻底杜绝 Tk 9.0 刷新裁剪/跳动）
        busy_lbl = tk.Label(utility_in, text=tr("ready"), font=(FONT, 9), fg=SUB, bg=CARD, anchor="e")
        busy_lbl.pack(side="right", padx=(0, px(2)))

        _bw, _bh = px(104), px(6)
        progress = tk.Canvas(utility_in, width=_bw, height=_bh, bg=CARD, highlightthickness=0, bd=0)
        progress.pack(side="right", padx=(px(10), px(10)))
        _prog_state = {"on": False, "pos": 0.0, "t0": 0.0, "after": None}

        def _prog_draw():
            try:
                if not progress.winfo_exists():
                    return
                progress.delete("all")
                if not _prog_state["on"]:
                    return
                _round_rect(progress, 0, 0, _bw, _bh, _bh / 2.0, fill=_PAL["DIV"])
                seg = _bw * 0.36
                x0 = -seg + (_bw + seg) * (_prog_state["pos"] % 1.0)
                cx1 = max(0.0, x0)
                cx2 = min(float(_bw), x0 + seg)
                if cx2 > cx1 + 1:
                    _round_rect(progress, cx1, 0, cx2, _bh, _bh / 2.0, fill=PRIMARY)
            except Exception:
                pass

        def _prog_tick():
            if not _prog_state["on"]:
                _prog_state["after"] = None
                return
            try:
                if not progress.winfo_exists():
                    _prog_state["after"] = None
                    return
                # 基于单调时钟推进，避免偶发调度抖动导致进度条停顿或忽快忽慢
                _prog_state["pos"] = ((time.perf_counter() - _prog_state["t0"]) / 1.05) % 1.0
                _prog_draw()
                _prog_state["after"] = root.after(20, _prog_tick)
            except Exception:
                _prog_state["after"] = None

        def _prog_start():
            if _prog_state["on"]:
                return
            _prog_state["on"] = True
            _prog_state["pos"] = 0.0
            _prog_state["t0"] = time.perf_counter()
            _prog_draw()
            _prog_state["after"] = root.after(20, _prog_tick)

        def _prog_stop():
            _prog_state["on"] = False
            aid = _prog_state.get("after")
            if aid is not None:
                try:
                    root.after_cancel(aid)
                except Exception:
                    pass
                _prog_state["after"] = None
            _prog_draw()

        if state["busy"]:
            busy_lbl.configure(text=tr("busy_default"), fg=PRIMARY)
            _prog_start()
        W["progress"] = progress
        W["prog_start"] = _prog_start
        W["prog_stop"] = _prog_stop
        W["busy_lbl"] = busy_lbl

        # ---- 日志 ----
        log_wrap = tk.Frame(content, bg=LOG_BG, highlightthickness=1, highlightbackground=_PAL["LOG_BD"])
        log_wrap.pack(fill="both", expand=True)

        log_head = tk.Frame(log_wrap, bg=_PAL["LOG_HEAD"])
        log_head.pack(fill="x")
        log_head_in = tk.Frame(log_head, bg=_PAL["LOG_HEAD"])
        log_head_in.pack(fill="x", padx=px(14), pady=(px(7), px(6)))
        tk.Label(log_head_in, text="●", font=(FONT, 8), fg="#10b981", bg=_PAL["LOG_HEAD"]).pack(side="left")
        tk.Label(log_head_in, text="  " + tr("log_title"), font=(FONT, 9, "bold"), fg=_PAL["LOG_TITLE"], bg=_PAL["LOG_HEAD"]).pack(side="left")
        flat_btn(
            log_head_in,
            tr("btn_clear"),
            lambda: (W["log_text"].delete("1.0", "end"), state["log_history"].clear()),
            width=0,
            bg=_PAL["LOG_CLR_BG"],
            fg=_PAL["LOG_CLR_FG"],
            hover=_PAL["LOG_CLR_HOVER"],
            outline=_PAL["LOG_CLR_BD"],
            padx=11,
            pady=2,
            font=(FONT, 8),
        ).pack(side="right")
        tk.Frame(log_wrap, bg=_PAL["LOG_BD"], height=1).pack(fill="x")

        log_body = tk.Frame(log_wrap, bg=LOG_BG)
        log_body.pack(fill="both", expand=True, padx=(px(14), px(6)), pady=(px(8), px(8)))
        log_text = tk.Text(
            log_body,
            bg=LOG_BG,
            fg=LOG_FG,
            insertbackground=LOG_FG,
            relief="flat",
            bd=0,
            highlightthickness=0,
            wrap="word",
            font=(MONO, 9),
            padx=px(2),
            pady=px(2),
            height=8,
            spacing1=px(3),
            state="normal",
        )
        log_text.pack(side="left", fill="both", expand=True)
        sb = _SlimSB(log_body, command=log_text.yview, bg=LOG_BG, track=_PAL["LOG_SB_TRACK"], thumb=_PAL["LOG_SB_THUMB"])
        sb.pack(side="right", fill="y", padx=(px(4), px(2)))
        log_text.configure(yscrollcommand=sb.set)
        if _PAL["DARK"]:
            log_text.tag_configure("ok", foreground="#34d399")
            log_text.tag_configure("net_good", foreground="#6ee7b7")
            log_text.tag_configure("warn", foreground="#fbbf24")
            log_text.tag_configure("net_bad", foreground="#fb923c")
            log_text.tag_configure("err", foreground="#fb7185")
            log_text.tag_configure("dim", foreground="#94a3b8")
            log_text.tag_configure("info", foreground="#e2e8f0")
        else:
            log_text.tag_configure("ok", foreground="#047857")
            log_text.tag_configure("net_good", foreground="#0f766e")
            log_text.tag_configure("warn", foreground="#b45309")
            log_text.tag_configure("net_bad", foreground="#c2410c")
            log_text.tag_configure("err", foreground="#be123c")
            log_text.tag_configure("dim", foreground="#64748b")
            log_text.tag_configure("info", foreground="#334155")
        log_text.bind("<Key>", _on_key)
        W["log_text"] = log_text
        for ts, msg, tag in state["log_history"]:
            try:
                log_text.insert("end", f"[{ts}] {msg}\n", tag)
            except Exception:
                pass
        log_text.see("end")
        # 让布局稳定后同步一次滚动区域（窗口尺寸/内容高度变化时自动刷新）
        try:
            root.after_idle(_sync_scroll)
        except Exception:
            pass

    # ---- 日志/线程工具 ----
    def log(msg: str, tag: str = "info") -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        state["log_history"].append((ts, msg, tag))
        if len(state["log_history"]) > 500:
            del state["log_history"][:150]
        lt = W.get("log_text")
        if lt is not None:
            try:
                lt.insert("end", f"[{ts}] {msg}\n", tag)
                lt.see("end")
            except Exception:
                pass

    def blog(msg: str, tag: str = "info") -> None:
        self_q.put(lambda m=msg, t=tag: log(m, t))

    def post(fn: Callable[[], None]) -> None:
        self_q.put(fn)

    def pick_path(key: str) -> str:
        return state["paths"].get(key, "")

    def _short_path(p: str) -> str:
        if not p:
            return tr("untitled_path")
        try:
            if p.lower().startswith(HOME.lower()):
                p = "~" + p[len(HOME):]
        except Exception:
            pass
        if len(p) <= 46:
            return p
        parts = [x for x in p.replace("/", "\\").split("\\") if x]
        if len(parts) >= 2:
            head = parts[0]
            tail_parts = []
            for seg in reversed(parts[1:]):
                if len(seg) > 22:
                    seg = "…" + seg[-19:]
                cand = "\\".join([seg] + tail_parts)
                if len(head) + 4 + len(cand) > 46 and tail_parts:
                    break
                tail_parts.insert(0, seg)
            out = head + "\\…\\" + "\\".join(tail_parts)
            if len(out) <= 50:
                return out
        return p[:18] + "…" + p[-26:]

    def update_summary() -> None:
        try:
            hero = W.get("hero")
            if hero is None:
                return
            vals = list(state["analyses"].values())
            total = len(TARGETS)
            done = sum(1 for a in vals if a and a.status == "patched")
            bad = sum(1 for a in vals if a and a.status in ("unknown", "error"))
            miss = sum(1 for a in vals if a and a.status == "missing")
            todo = sum(1 for a in vals if a and a.status == "unpatched")
            installed = max(1, total - miss)
            if not vals or all(a is None for a in vals):
                msg = tr("summary_detecting")
                dot_col = "#60a5fa"
            elif bad and miss:
                msg = tr("summary_bad_miss", bad=bad, miss=miss)
                dot_col = "#fb7185"
            elif bad:
                msg = tr("summary_bad", bad=bad)
                dot_col = "#fb7185"
            elif todo:
                msg = tr("summary_todo", done=done, installed=installed, todo=todo)
                dot_col = "#fbbf24"
            elif miss:
                msg = tr("summary_miss", done=done, installed=installed, miss=miss)
                dot_col = "#34d399"
            elif done == total:
                msg = tr("summary_all", total=total)
                dot_col = "#34d399"
            else:
                msg = tr("summary_ok", done=done, total=total)
                dot_col = "#34d399"
            W["summary_full"] = msg
            W["summary_dot_color"] = dot_col
            hero.itemconfigure(W["summary_item"], text=msg)
            _layout_hero()
        except Exception:
            pass

    # ---- 渲染卡片 ----
    def apply_card(a: Optional[Analysis], key: str) -> None:
        w = state["widgets"].get(key)
        if not w:
            return
        t = next(x for x in TARGETS if x.key == key)
        path = pick_path(key)
        _style = _status_style()
        if a is None:
            text, bbg, bfg, accent = _style["busy"]
            w["badge"].set(text, bbg, bfg, _status_outline("busy"))
            w["accent"].configure(bg=accent)
            w["path"].configure(text=_short_path(path))
            w["ver"].configure(text=tr("chip_ver_dash"), fg=_PAL["VER_FG"], bg=_PAL["VER_BG"])
            w["size"].configure(text=tr("chip_size_dash"))
            w["time"].configure(text=tr("chip_time_dash"))
            w["chip_state"]["show_lock"] = False
            w["layout_chips"]()
            w["detail"].configure(text=tr("scanning"), fg=SUB)
            w["patch"].configure(state="disabled", text=tr("btn_fix_now"), bg=_PAL["DIS_BG"], fg=GRAY, outline=_PAL["DIS_BD"], activebackground=_PAL["DIS_BG"], disabledforeground=GRAY)
            w["restore"].configure(state="disabled")
            w["browse"].configure(state="normal")
            w["open"].configure(state="disabled")
            update_summary()
            return

        text, bbg, bfg, accent = _style.get(a.status, (tr("status_unknown_badge"), _PAL["CHIP_BG"], SUB, "#94a3b8"))
        w["badge"].set(text, bbg, bfg, _status_outline(a.status))
        w["accent"].configure(bg=accent)
        w["path"].configure(text=_short_path(a.path))

        if a.status == "missing":
            w["ver"].configure(text=tr("chip_ver_dash"), fg=_PAL["VER_FG"], bg=_PAL["VER_BG"])
            w["size"].configure(text=tr("chip_size_dash"))
            w["time"].configure(text=tr("chip_time_dash"))
            w["chip_state"]["show_lock"] = False
            w["layout_chips"]()
            w["detail"].configure(text=tr("detail_missing"), fg=SUB)
            w["patch"].configure(state="disabled", text=tr("btn_fix_now"), bg=_PAL["DIS_BG"], fg=GRAY, outline=_PAL["DIS_BD"], activebackground=_PAL["DIS_BG"], disabledforeground=GRAY)
            w["restore"].configure(state="disabled")
            w["browse"].configure(state="normal")
            w["open"].configure(state="disabled")
        elif a.status == "error":
            w["ver"].configure(text=tr("chip_ver_dash"), fg=_PAL["VER_FG"], bg=_PAL["VER_BG"])
            w["size"].configure(text=tr("chip_size_dash"))
            w["time"].configure(text=tr("chip_time_dash"))
            w["chip_state"]["show_lock"] = False
            w["layout_chips"]()
            w["detail"].configure(text=tr("detail_error", err=a.error), fg=DANGER)
            w["patch"].configure(state="disabled", text=tr("btn_fix_now"), bg=_PAL["DIS_BG"], fg=GRAY, outline=_PAL["DIS_BD"], activebackground=_PAL["DIS_BG"], disabledforeground=GRAY)
            w["restore"].configure(state="normal" if has_usable_backup(t, a.path) else "disabled")
            w["browse"].configure(state="normal")
            w["open"].configure(state="normal")
        else:
            w["ver"].configure(text=tr("chip_ver", v=a.version) if a.version else tr("chip_ver_unknown"))
            w["size"].configure(text=tr("chip_size", v=fmt_size(a.size)))
            w["time"].configure(text=tr("chip_time", v=fmt_time(a.mtime)))
            w["chip_state"]["show_lock"] = bool(a.locked)
            w["layout_chips"]()

            if a.status == "unknown":
                detail = a.reason or a.detail or tr("detail_unknown_fallback")
                if a.reason and a.detail:
                    detail = f"{a.detail} · {a.reason}"
                fg_detail = DANGER
            elif a.status == "patched":
                detail = tr("detail_patched", detail=a.detail) if a.detail else tr("detail_patched_plain")
                fg_detail = OK
            elif a.status == "unpatched":
                detail = tr("detail_unpatched", detail=a.detail) if a.detail else tr("detail_unpatched_plain")
                fg_detail = WARN
            else:
                detail = a.detail or ""
                fg_detail = _PAL["DETAIL"]
            w["detail"].configure(text=detail, fg=fg_detail)

            if a.status == "unpatched":
                w["patch"].configure(
                    state="normal",
                    text=tr("btn_fix_now"),
                    bg=PRIMARY,
                    fg="#ffffff",
                    outline=PRIMARY,
                    activebackground=PRIMARY_HOVER,
                    disabledforeground="#ffffff",
                )
            elif a.status == "patched":
                w["patch"].configure(
                    state="disabled",
                    text=tr("btn_fixed"),
                    bg=_PAL["OK_BTN_BG"],
                    fg=_PAL["OK_BTN_FG"],
                    outline=_PAL["OK_BTN_BD"],
                    activebackground=_PAL["OK_BTN_BG"],
                    disabledforeground=_PAL["OK_BTN_FG"],
                )
            else:
                w["patch"].configure(
                    state="disabled",
                    text=tr("btn_cannot_fix"),
                    bg=_PAL["DIS_BG"],
                    fg=GRAY,
                    outline=_PAL["DIS_BD"],
                    activebackground=_PAL["DIS_BG"],
                    disabledforeground=GRAY,
                )
            can_res = has_usable_backup(t, a.path) or (a.status == "patched" and t.kind in ("agy", "vscode"))
            w["restore"].configure(state="normal" if can_res else "disabled")
            w["browse"].configure(state="normal")
            w["open"].configure(state="normal")
        update_summary()

    # ---- 刷新（并行扫描 + 逐张卡片即时更新） ----
    def refresh_all() -> None:
        if state["busy"]:
            return
        allow_dyn = bool(state["cfg"].get("dynamic_engine", True))
        set_busy_local(True, tr("scanning"))
        _bs = _status_style()["busy"]
        for t in TARGETS:
            if state["analyses"].get(t.key) is None:
                apply_card(None, t.key)
            else:
                # 保留已有信息避免刷新时闪烁跳动，仅切换徽章为检测中
                w = state["widgets"].get(t.key)
                if w:
                    w["badge"].set(_bs[0], _bs[1], _bs[2], _status_outline("busy"))
                    w["patch"].configure(state="disabled")
                    w["restore"].configure(state="disabled")

        def _scan_one(t: Target):
            p = state["paths"].get(t.key, "")
            try:
                return t, analyze_target(t, p, allow_dynamic=allow_dyn)
            except Exception as e:
                return t, Analysis(target=t, path=p, status="error", error=str(e))

        def work():
            def _emit_one(t: Target, a: Analysis):
                state["analyses"][t.key] = a
                apply_card(a, t.key)
                if a.status in ("unpatched", "unknown", "error", "missing"):
                    log(
                        tr(
                            "log_scan_result_warn",
                            title=target_title(t),
                            status=_status_name(a.status),
                            reason=a.reason or a.detail or "",
                        ),
                        "warn" if a.status != "missing" else "dim",
                    )
                else:
                    log(
                        tr(
                            "log_scan_result_ok",
                            title=target_title(t),
                            status=_status_name(a.status),
                            detail=a.detail,
                        ),
                        "ok",
                    )
                if getattr(a, "dynamic", False):
                    log(tr("log_dyn_gate_used", title=target_title(t), detail=a.detail), "info")
                elif not allow_dyn and a.status == "unknown" and t.kind in ("manager", "agy"):
                    log(tr("log_dyn_disabled", title=target_title(t)), "dim")

            def done():
                set_busy_local(False)
                if os.environ.get("AGYFIX_SETTINGS_TEST") == "1" and not state.get("_st_settings"):
                    state["_st_settings"] = True
                    root.after(250, lambda: open_settings())
                bad_targets = []
                for t in TARGETS:
                    a = state["analyses"].get(t.key)
                    if a is not None and a.status in ("unknown", "error"):
                        bad_targets.append((t, a.reason or a.error or tr("detail_unknown_fallback")))
                if bad_targets:
                    root.after(200, lambda bt=bad_targets: _maybe_prompt_feedback(bt, dedupe=True))

            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=len(TARGETS)) as ex:
                    futs = [ex.submit(_scan_one, t) for t in TARGETS]
                    for fut in concurrent.futures.as_completed(futs):
                        t, a = fut.result()
                        post(lambda _t=t, _a=a: _emit_one(_t, _a))
            finally:
                post(done)

        threading.Thread(target=work, daemon=True).start()

    def set_busy_local(b: bool, text: str = "") -> None:
        state["busy"] = b
        busy_lbl = W.get("busy_lbl")
        if b:
            fn = W.get("prog_start")
            if fn:
                fn()
            if busy_lbl is not None:
                busy_lbl.configure(text=text or tr("busy_default"), fg=PRIMARY)
        else:
            fn = W.get("prog_stop")
            if fn:
                fn()
            if busy_lbl is not None:
                busy_lbl.configure(text=tr("ready"), fg=SUB)
        st = "disabled" if b else "normal"
        try:
            W["btn_all"].configure(state=st)
            W["btn_refresh"].configure(state=st)
            ra = W.get("btn_restore_all")
            if ra is not None:
                if b:
                    ra.configure(state="disabled")
                else:
                    any_res = any(has_usable_backup(t, state["paths"].get(t.key, "")) for t in TARGETS)
                    ra.configure(state="normal" if any_res else "disabled")
        except Exception:
            pass
        for key, w in state["widgets"].items():
            if b:
                w["patch"].configure(state="disabled")
                w["restore"].configure(state="disabled")
            else:
                apply_card(state["analyses"].get(key), key)
        update_summary()

    # ---- 未知错误反馈弹窗 ----
    def _show_feedback_dialog(details: str = "", url: str = ISSUES_URL) -> bool:
        dlg = tk.Toplevel(root, bg=CARD)
        dlg.title(tr("fb_title"))
        _silent_dlg = _silent_selftest and not os.environ.get("AGYFIX_FB_SHOT")
        if _silent_dlg:
            try:
                dlg.attributes("-alpha", 0.0)
            except Exception:
                pass
        _dw = min(px(560), sw - px(40))
        _dh = min(px(360 if details else 255), sh - px(90))
        _dx = -20000 if _silent_dlg else max(0, (sw - _dw) // 2)
        _dy = -20000 if _silent_dlg else max(0, (sh - _dh) // 3)
        dlg.geometry(f"{_dw}x{_dh}+{_dx}+{_dy}")
        dlg.minsize(min(px(460), sw - px(40)), min(px(230), sh - px(90)))
        dlg.transient(root)
        try:
            if not _silent_dlg:
                dlg.grab_set()
        except Exception:
            pass

        head = tk.Frame(dlg, bg=CARD)
        head.pack(fill="x", padx=px(20), pady=(px(16), px(8)))
        tk.Frame(head, bg=WARN, width=px(4), height=px(22)).pack(side="left", padx=(0, px(10)))
        tk.Label(head, text=tr("fb_heading"), font=(FONT, 12, "bold"), fg=TEXT, bg=CARD).pack(side="left")

        tk.Label(
            dlg,
            text=tr("fb_body", url=url),
            font=(FONT, 9),
            fg=_PAL["DETAIL"],
            bg=CARD,
            justify="left",
            wraplength=max(px(280), _dw - px(44)),
            anchor="w",
        ).pack(fill="x", padx=px(20), pady=(0, px(8)))

        if details:
            tk.Label(dlg, text=tr("fb_detail_label"), font=(FONT, 8, "bold"), fg=SUB, bg=CARD, anchor="w").pack(
                fill="x", padx=px(20), pady=(px(2), px(3))
            )
            dwrap = tk.Frame(dlg, bg=_PAL["PATH_BG"], highlightthickness=1, highlightbackground=BORDER)
            dwrap.pack(fill="both", expand=True, padx=px(20), pady=(0, px(4)))
            dtxt = tk.Text(
                dwrap,
                wrap="word",
                font=(MONO, 8),
                bg=_PAL["PATH_BG"],
                fg=_PAL["DETAIL"],
                relief="flat",
                bd=0,
                highlightthickness=0,
                padx=px(10),
                pady=px(8),
                height=4,
            )
            dsb = _SlimSB(dwrap, command=dtxt.yview, bg=_PAL["PATH_BG"], track=_PAL["DIV"], thumb=MUTED)
            dsb.pack(side="right", fill="y", padx=(px(4), px(4)))
            dtxt.pack(side="left", fill="both", expand=True)
            dtxt.configure(yscrollcommand=dsb.set)
            dtxt.insert("1.0", details.strip())
            dtxt.configure(state="disabled")

        bar = tk.Frame(dlg, bg=CARD)
        bar.pack(fill="x", padx=px(20), pady=(px(10), px(14)))
        res = {"yes": False}

        def _no():
            res["yes"] = False
            dlg.destroy()

        def _yes():
            res["yes"] = True
            open_url_safe(url)
            dlg.destroy()

        def _copy_d():
            try:
                text = build_diagnostics()
                root.clipboard_clear()
                root.clipboard_append(text)
                btn_cp.configure(text=tr("fb_copied"))
            except Exception as e:
                log(tr("log_copy_failed", e=e), "err")

        dlg.protocol("WM_DELETE_WINDOW", _no)
        btn_cp = flat_btn(
            bar,
            tr("fb_copy_diag"),
            _copy_d,
            width=0,
            padx=12,
            pady=6,
            bg=_PAL["SEC_BG"],
            fg=_PAL["SEC_FG"],
            hover=_PAL["SEC_HOVER"],
            outline=_PAL["SEC_BD"],
        )
        btn_cp.pack(side="left")

        btn_yes = flat_btn(bar, tr("fb_yes"), _yes, primary=True, width=0, padx=14, pady=6)
        btn_yes.configure(font=(FONT, 9, "bold"))
        btn_yes.pack(side="right")

        btn_no = flat_btn(
            bar,
            tr("fb_no"),
            _no,
            width=0,
            padx=14,
            pady=6,
            bg=_PAL["SEC_BG"],
            fg=_PAL["SEC_FG"],
            hover=_PAL["SEC_HOVER"],
            outline=_PAL["SEC_BD"],
        )
        btn_no.pack(side="right", padx=(0, px(8)))

        if os.environ.get("AGYFIX_AUDIT") == "1" and os.environ.get("AGYFIX_SELFTEST") == "1":
            def _audit_fb():
                try:
                    audit_widgets(dlg, "AUDIT_FEEDBACK")
                    _items = [k for k in bar.winfo_children() if k.winfo_ismapped()]
                    _items.sort(key=lambda w: w.winfo_rootx())
                    _ov = False
                    for _i in range(len(_items) - 1):
                        if _items[_i].winfo_rootx() + _items[_i].winfo_width() > _items[_i + 1].winfo_rootx() + 1:
                            _ov = True
                    print(f"AUDIT_FEEDBACK_BAR overlap={_ov}")
                except Exception as e:
                    print("AUDIT_FEEDBACK_FAIL", e)
                try:
                    dlg.destroy()
                except Exception:
                    pass

            dlg.after(700, _audit_fb)

        dlg.wait_window()
        return res["yes"]

    def _maybe_prompt_feedback(failed_items: List[Tuple[Target, str]], *, dedupe: bool = False) -> None:
        if not failed_items or os.environ.get("AGYFIX_SELFTEST") == "1":
            return
        seen = state.setdefault("feedback_shown", set())
        if dedupe:
            fresh = []
            for t, msg in failed_items:
                a = state["analyses"].get(t.key)
                sig = (t.key, a.status if a else "", a.version if a else "", a.size if a else 0)
                if sig not in seen:
                    seen.add(sig)
                    fresh.append((t, msg))
            if not fresh:
                return
            failed_items = fresh
        lines = []
        for t, msg in failed_items:
            a = state["analyses"].get(t.key)
            ver = f" v{a.version}" if (a and a.version) else ""
            lines.append(f"- {target_title(t)}{ver}: {msg}")
        _show_feedback_dialog("\n".join(lines))

    # ---- 错误处理 ----
    def handle_error(title: str, msg: str, retry: Optional[Callable[[], None]] = None, procs=None):
        log(tr("log_error_line", title=title, msg=msg), "err")
        if procs:
            auto_kill = bool(state["cfg"].get("auto_kill_locked", False))
            if auto_kill or messagebox.askyesno(
                tr("msg_occupied_title"),
                tr("msg_occupied_retry", msg=msg, procs=", ".join(procs)),
                parent=root,
            ):
                _kill_procs(procs)
                time.sleep(1.0)
                if retry:
                    retry()
                return
        messagebox.showwarning(tr("msg_tip_title"), msg, parent=root)

    # ---- 刷新单个卡片 ----
    def _refresh_card(key: str) -> None:
        t = next(x for x in TARGETS if x.key == key)
        path = state["paths"].get(key, "")
        try:
            a = analyze_target(t, path, check_locked=False, allow_dynamic=bool(state["cfg"].get("dynamic_engine", True)))
        except Exception as e:
            a = Analysis(target=t, path=path, status="error", error=str(e))
        state["analyses"][key] = a
        apply_card(a, key)

    # ---- 单目标修复 ----
    def patch_one(key: str) -> None:
        t = next(x for x in TARGETS if x.key == key)
        if state["busy"]:
            return
        a = state["analyses"].get(key)
        if a and a.status == "patched":
            log(tr("log_fix_already", title=target_title(t)), "ok")
            return
        path = state["paths"].get(key, "")
        allow_dyn = bool(state["cfg"].get("dynamic_engine", True))
        rec_undo = bool(state["cfg"].get("undo_journal", True))
        set_busy_local(True, tr("busy_fix", title=target_title(t)))

        def work():
            err = None
            locked = None
            try:
                _, err = patch_target(t, path, blog, allow_dynamic=allow_dyn, record_undo=rec_undo)
            except LockedError as e:
                locked = e
            except Exception as e:
                blog(traceback.format_exc(limit=3).strip(), "dim")
                err = f"{type(e).__name__}: {e}"

            def finish():
                _refresh_card(key)
                set_busy_local(False)
                if locked is not None:
                    handle_error(target_title(t), str(locked), retry=lambda: patch_one(key), procs=locked.procs)
                elif err:
                    log(tr("log_error_line", title=target_title(t), msg=err), "err")
                    a_now = state["analyses"].get(key)
                    if a_now is not None and a_now.status == "missing":
                        handle_error(target_title(t), err, retry=lambda: patch_one(key))
                    else:
                        _maybe_prompt_feedback([(t, err)], dedupe=False)

            post(finish)

        threading.Thread(target=work, daemon=True).start()

    # ---- 单目标还原（Tier 1 .agybak → Tier 2 Undo Journal → Tier 3 可选逆向） ----
    def restore_one(key: str) -> None:
        t = next(x for x in TARGETS if x.key == key)
        if state["busy"]:
            return
        path = state["paths"].get(key, "")
        bak = path + t.backup_ext
        has_bak = os.path.isfile(bak)
        has_undo = has_valid_undo(t, path)
        allow_t3 = False
        if has_bak:
            prompt = tr("msg_restore_confirm", bak=os.path.basename(bak), path=os.path.basename(path))
        elif has_undo:
            prompt = tr("msg_restore_confirm_undo", path=os.path.basename(path))
        else:
            ok3, _kind3 = can_tier3_unpatch(t, path)
            if not ok3:
                messagebox.showinfo(tr("msg_restore_title"), tr("err_tier3_unsupported"), parent=root)
                return
            allow_t3 = True
            prompt = tr("msg_restore_confirm_tier3", path=os.path.basename(path))
        if not messagebox.askyesno(tr("msg_restore_title"), prompt, parent=root):
            return
        set_busy_local(True, tr("busy_restore", title=target_title(t)))

        def work():
            err = None
            locked = None
            try:
                err = restore_target(t, path, blog, allow_tier3=allow_t3)
            except LockedError as e:
                locked = e
            except Exception as e:
                blog(traceback.format_exc(limit=3).strip(), "dim")
                err = f"{type(e).__name__}: {e}"

            def finish():
                _refresh_card(key)
                set_busy_local(False)
                if locked is not None:
                    handle_error(target_title(t), str(locked), retry=lambda: restore_one(key), procs=locked.procs)
                elif err:
                    handle_error(target_title(t), err)

            post(finish)

        threading.Thread(target=work, daemon=True).start()

    # ---- 一键全部还原（仅处理具备 Tier 1/2 还原源的目标） ----
    def restore_all() -> None:
        if state["busy"]:
            return
        targets = [t for t in TARGETS if has_usable_backup(t, state["paths"].get(t.key, ""))]
        if not targets:
            log(tr("log_restore_all_none"), "dim")
            messagebox.showinfo(tr("msg_restore_title"), tr("msg_restore_source_none"), parent=root)
            return
        if not messagebox.askyesno(
            tr("msg_restore_confirm_all_title"),
            tr("msg_restore_all_confirm", n=len(targets)),
            parent=root,
        ):
            return
        set_busy_local(True, tr("busy_restore_all"))

        def work():
            ok_n = fail_n = 0
            for t in targets:
                p = state["paths"].get(t.key, "")
                try:
                    err = restore_target(t, p, blog, allow_tier3=False)
                    if err:
                        fail_n += 1
                        blog(tr("log_error_line", title=target_title(t), msg=err), "warn")
                    else:
                        ok_n += 1
                except Exception as e:
                    fail_n += 1
                    blog(tr("log_error_line", title=target_title(t), msg=f"{type(e).__name__}: {e}"), "err")

            def finish():
                for t in TARGETS:
                    _refresh_card(t.key)
                set_busy_local(False)
                log(tr("log_restore_all_done", ok=ok_n, fail=fail_n), "ok" if fail_n == 0 else "warn")

            post(finish)

        threading.Thread(target=work, daemon=True).start()

    # ---- 一键全部修复 ----
    def patch_all() -> None:
        if state["busy"]:
            return
        pending = []
        for t in TARGETS:
            a = state["analyses"].get(t.key)
            if a is None or a.status != "patched":
                pending.append(t)
        if not pending:
            log(tr("log_all_done"), "ok")
            return
        set_busy_local(True, tr("busy_fix_all"))

        def work():
            locked_list = []
            failed_list: List[Tuple[Target, str]] = []
            for t in pending:
                p = state["paths"].get(t.key, "")
                a = state["analyses"].get(t.key)
                if a is not None and a.status == "missing":
                    blog(tr("log_skip_missing", title=target_title(t)), "warn")
                    continue
                if a is not None and a.status == "unknown":
                    reason = a.reason or tr("detail_unknown_fallback")
                    blog(tr("log_skip_unknown", title=target_title(t), reason=reason), "err")
                    failed_list.append((t, reason))
                    continue
                try:
                    _, err = patch_target(
                        t,
                        p,
                        blog,
                        allow_dynamic=bool(state["cfg"].get("dynamic_engine", True)),
                        record_undo=bool(state["cfg"].get("undo_journal", True)),
                    )
                    if err:
                        blog(tr("log_fix_incomplete", title=target_title(t), err=err), "err")
                        failed_list.append((t, err))
                except LockedError as e:
                    locked_list.append((t, e))
                    blog(tr("log_busy_target", title=target_title(t), e=e), "err")
                except Exception as e:
                    msg = f"{type(e).__name__}: {e}"
                    blog(tr("log_fix_exception", title=target_title(t), type=type(e).__name__, e=e), "err")
                    failed_list.append((t, msg))

            def finish():
                for t in TARGETS:
                    _refresh_card(t.key)
                set_busy_local(False)
                if locked_list:
                    procs = []
                    for t, e in locked_list:
                        for n in e.procs:
                            if n not in procs:
                                procs.append(n)
                    titles = tr("list_sep").join(target_title(t) for t, _ in locked_list)
                    if messagebox.askyesno(
                        tr("msg_occupied_title"),
                        tr("msg_occupied_all", titles=titles, procs=", ".join(procs)),
                        parent=root,
                    ):
                        _kill_procs(procs)
                        time.sleep(1.0)
                        patch_all()
                        return
                if failed_list:
                    _maybe_prompt_feedback(failed_list, dedupe=False)

            post(finish)

        threading.Thread(target=work, daemon=True).start()

    # ---- 网络诊断 ----
    _NET_TIER_TAG = {
        "excellent": "ok",
        "good": "net_good",
        "fair": "warn",
        "poor": "net_bad",
        "severe": "err",
        "fail": "err",
    }
    _NET_TIER_ICON = {
        "excellent": "✓",
        "good": "✓",
        "fair": "▲",
        "poor": "⚠",
        "severe": "✗",
        "fail": "✗",
    }

    def net_check() -> None:
        if state["busy"]:
            return
        try:
            _to = float(state["cfg"].get("net_timeout", 6.0))
        except Exception:
            _to = 6.0
        set_busy_local(True, tr("busy_net"))
        blog(tr("log_net_start", to=f"{_to:g}"), "info")

        def work():
            res = network_check_detailed(timeout=_to)
            state["net_result"] = res
            for r in res:
                tier = r["tier"]
                tag = _NET_TIER_TAG.get(tier, "info")
                icon = _NET_TIER_ICON.get(tier, "•")
                label = tr("net_tier_" + tier)
                blog(f"{icon} {r['host']}: {r['info']} [{label}]", tag)
            sm = summarize_network_results(res)
            ov = sm["overall"]
            if ov == "all_bad":
                blog(tr("log_net_all_bad"), "err")
            elif ov == "partial":
                if sm["avg_ms"] is not None:
                    blog(
                        tr("log_net_partial_with_ms", bad=sm["bad"], total=sm["total"], avg=sm["avg_ms"], max=sm["max_ms"]),
                        "warn",
                    )
                else:
                    blog(tr("log_net_partial", bad=sm["bad"], total=sm["total"]), "warn")
            elif ov == "excellent":
                blog(tr("log_net_excellent", avg=sm["avg_ms"], max=sm["max_ms"]), "ok")
            elif ov == "good":
                blog(tr("log_net_good", avg=sm["avg_ms"], max=sm["max_ms"]), "net_good")
            elif ov == "fair":
                blog(tr("log_net_fair", avg=sm["avg_ms"], max=sm["max_ms"]), "warn")
            elif ov == "poor":
                blog(tr("log_net_poor", avg=sm["avg_ms"], max=sm["max_ms"]), "net_bad")
            else:
                blog(tr("log_net_severe", avg=sm["avg_ms"], max=sm["max_ms"]), "err")
            post(lambda: set_busy_local(False))

        threading.Thread(target=work, daemon=True).start()

    # ---- 诊断信息 ----
    def build_diagnostics() -> str:
        lines = [
            tr(
                "diag_header",
                ver=APP_VERSION,
                ts=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            )
        ]
        for t in TARGETS:
            a = state["analyses"].get(t.key)
            lines.append(f"\n[{t.key}] {target_title(t)}")
            if not a:
                lines.append("  " + tr("diag_not_scanned"))
                continue
            lines.append(f"  path   : {a.path}")
            lines.append(f"  exists : {a.exists}  size={a.size}  mtime={fmt_time(a.mtime)}  locked={a.locked}")
            lines.append(f"  status : {a.status}  version={a.version or '-'}")
            if a.detail:
                lines.append(f"  detail : {a.detail}")
            if a.reason:
                lines.append(f"  reason : {a.reason}")
            if a.error:
                lines.append(f"  error  : {a.error}")
        if state.get("net_result"):
            lines.append(f"\n[{tr('diag_net_header')}]")
            for item in state["net_result"]:
                if isinstance(item, dict):
                    lbl = tr("net_tier_" + item.get("tier", "fail"))
                    lines.append(f"  {'OK ' if item.get('ok') else 'ERR'} {item.get('host')}: {item.get('info')} [{lbl}]")
                else:
                    h, ok, info = item
                    lines.append(f"  {'OK ' if ok else 'ERR'} {h}: {info}")
        lines.append("\n" + tr("diag_footer"))
        return "\n".join(lines)

    def copy_diag() -> None:
        text = build_diagnostics()
        try:
            root.clipboard_clear()
            root.clipboard_append(text)
            log(tr("log_diag_copied"), "ok")
        except Exception as e:
            log(tr("log_copy_failed", e=e), "err")
        messagebox.showinfo(tr("msg_diag_title"), tr("msg_diag_copied"), parent=root)

    # ---- 浏览/打开目录 ----
    def browse(key: str) -> None:
        t = next(x for x in TARGETS if x.key == key)
        init = state["paths"].get(key) or (t.candidates[0] if t.candidates else HOME)
        init_dir = os.path.dirname(init)
        path = filedialog.askopenfilename(
            title=tr("msg_browse_title", title=target_title(t)),
            initialdir=init_dir if os.path.isdir(init_dir) else HOME,
            filetypes=[(tr("msg_browse_exe"), "*.exe"), (tr("msg_browse_all"), "*.*")],
            parent=root,
        )
        if not path:
            return
        cfg = load_config()
        cfg[key] = path
        save_config(cfg)
        state["cfg"] = cfg
        state["paths"][key] = path
        log(tr("log_browse_selected", title=target_title(t), path=path), "info")
        refresh_all()

    def open_dir(key: str) -> None:
        p = state["paths"].get(key, "")
        d = os.path.dirname(p)
        if d and os.path.isdir(d):
            try:
                os.startfile(d)  # type: ignore[attr-defined]
            except Exception as e:
                log(tr("log_open_dir_failed", e=e), "err")

    # ---- 设置弹窗（语言 / 主题 / 规则库 / 扫描与安全 / 备份与回滚 / 网络超时） ----
    def open_settings() -> None:
        if state["busy"]:
            return
        dlg = tk.Toplevel(root, bg=CARD)
        dlg.title(tr("dlg_settings_title"))
        _silent_dlg = _silent_selftest and not os.environ.get("AGYFIX_SETTINGS_SHOT")
        if _silent_dlg:
            try:
                dlg.attributes("-alpha", 0.0)
            except Exception:
                pass
        try:
            dlg.transient(root)
            if not _silent_dlg:
                dlg.grab_set()
        except Exception:
            pass
        _dw = min(px(620), sw - px(40))
        _dh = min(px(660), sh - px(90))
        dlg.geometry(f"{_dw}x{_dh}+-20000+-20000" if _silent_dlg else f"{_dw}x{_dh}")
        dlg.resizable(False, True)

        head = tk.Frame(dlg, bg=HERO)
        head.pack(fill="x")
        tk.Frame(head, bg=PRIMARY, width=px(4), height=px(22)).pack(side="left", padx=(px(18), px(10)), pady=px(13))
        tk.Label(head, text=tr("settings_heading"), font=(FONT, 13, "bold"), fg=_PAL["HERO_TITLE"], bg=HERO).pack(side="left")
        tk.Label(head, text="AGY Fix v" + APP_VERSION, font=(MONO, 8), fg=_PAL["HERO_SUB"], bg=HERO).pack(side="right", padx=px(18))
        tk.Frame(dlg, bg=_PAL["HERO_LINE"], height=1).pack(fill="x")

        # 可滚动主体（防止小屏或高 DPI 裁切）
        sc_wrap = tk.Frame(dlg, bg=CARD)
        sc_wrap.pack(fill="both", expand=True)
        sc_cv = tk.Canvas(sc_wrap, bg=CARD, highlightthickness=0, bd=0)
        sc_sb = _SlimSB(sc_wrap, command=sc_cv.yview, bg=CARD, track=_PAL["DIV"], thumb=MUTED)
        sc_cv.configure(yscrollcommand=sc_sb.set)
        sc_cv.pack(side="left", fill="both", expand=True)
        body = tk.Frame(sc_cv, bg=CARD)
        _body_win = sc_cv.create_window((0, 0), window=body, anchor="nw")

        def _sync_s(_e=None):
            try:
                cw = sc_cv.winfo_width()
                ch = sc_cv.winfo_height()
                if cw < 20:
                    return
                sc_cv.itemconfigure(_body_win, width=cw)
                req = body.winfo_reqheight()
                sc_cv.configure(scrollregion=(0, 0, cw, max(req, ch)))
                if req > ch + 1:
                    if not sc_sb.winfo_ismapped():
                        sc_sb.pack(side="right", fill="y", before=sc_cv)
                    sc_sb.set(*sc_cv.yview())
                else:
                    if sc_sb.winfo_ismapped():
                        sc_sb.pack_forget()
                    sc_cv.yview_moveto(0.0)
            except Exception:
                pass

        sc_cv.bind("<Configure>", _sync_s)
        body.bind("<Configure>", _sync_s)
        W["_active_dlg_scroll"] = sc_cv

        # 弹窗内任意位置滚轮均可滚动（不仅限于 Canvas 空白区）
        def _dlg_wheel(e):
            try:
                step = -1 if e.delta > 0 else 1
                n = max(1, int(round(abs(e.delta) / 120.0)))
                sc_cv.yview_scroll(step * n, "units")
                return "break"
            except Exception:
                return None

        dlg.bind("<MouseWheel>", _dlg_wheel)

        def _on_dlg_destroy(e):
            if e.widget is dlg:
                if W.get("_active_dlg_scroll") is sc_cv:
                    W["_active_dlg_scroll"] = None

        dlg.bind("<Destroy>", _on_dlg_destroy)

        pad_in = tk.Frame(body, bg=CARD)
        pad_in.pack(fill="both", expand=True, padx=px(20), pady=(px(14), px(10)))
        wrap_w = max(px(220), _dw - px(96))

        def _save_pref(k: str, val) -> None:
            cfg = load_config()
            cfg[k] = val
            if os.environ.get("AGYFIX_SELFTEST") != "1":
                save_config(cfg)
            state["cfg"] = cfg

        def _desc_lbl(parent, text: str, pad_left: int = 0, pad_top: int = 2, pad_bot: int = 4):
            tk.Label(
                parent,
                text=text,
                font=(FONT, 8),
                fg=SUB,
                bg=CARD,
                anchor="w",
                justify="left",
                wraplength=max(px(180), wrap_w - px(pad_left)),
            ).pack(anchor="w", padx=(px(pad_left), 0), pady=(px(pad_top), px(pad_bot)))

        def _section(title: str, top_pad: int = 12, desc: str = ""):
            tk.Frame(pad_in, bg=_PAL["DIV"], height=1).pack(fill="x", pady=(px(top_pad), px(10)))
            tk.Label(pad_in, text=title, font=(FONT, 10, "bold"), fg=TEXT, bg=CARD, anchor="w").pack(anchor="w")
            if desc:
                _desc_lbl(pad_in, desc, pad_top=2, pad_bot=6)

        def _toggle_row(parent, text: str, cfg_key: str, default: bool = True, desc: str = ""):
            var = tk.BooleanVar(value=bool(state["cfg"].get(cfg_key, default)))

            def _on_toggle():
                _save_pref(cfg_key, bool(var.get()))

            cb = tk.Checkbutton(
                parent,
                text=text,
                variable=var,
                command=_on_toggle,
                font=(FONT, 9),
                fg=TEXT,
                bg=CARD,
                activebackground=CARD,
                activeforeground=TEXT,
                selectcolor=_PAL["INPUT_BG"],
                highlightthickness=0,
                bd=0,
                anchor="w",
                justify="left",
                wraplength=wrap_w - px(24),
                cursor="hand2",
            )
            cb.pack(anchor="w", pady=(px(5), 0))
            if desc:
                _desc_lbl(parent, desc, pad_left=22, pad_top=0, pad_bot=3)
            return var

        def _open_folder(d: str) -> None:
            try:
                os.makedirs(d, exist_ok=True)
                os.startfile(d)  # type: ignore[attr-defined]
            except Exception as e:
                log(tr("log_open_dir_failed", e=e), "err")

        # 1. 界面语言
        tk.Label(pad_in, text=tr("settings_lang_title"), font=(FONT, 10, "bold"), fg=TEXT, bg=CARD).pack(anchor="w")
        tk.Label(pad_in, text=tr("settings_lang_desc"), font=(FONT, 8), fg=SUB, bg=CARD, wraplength=wrap_w, justify="left").pack(anchor="w", pady=(px(2), px(6)))
        lang_row = tk.Frame(pad_in, bg=CARD)
        lang_row.pack(anchor="w")

        def _choose_lang(code: str) -> None:
            try:
                dlg.grab_release()
                dlg.destroy()
            except Exception:
                pass
            if code != LANG:
                apply_language(code)

        for code, label in (("zh", "简体中文"), ("en", "English")):
            active = code == LANG
            flat_btn(
                lang_row,
                label + ("  ✓" if active else ""),
                lambda c=code: _choose_lang(c),
                width=11,
                padx=14,
                pady=6,
                font=(FONT, 9, "bold" if active else "normal"),
                bg=PRIMARY if active else _PAL["SEC_BG"],
                fg="#ffffff" if active else _PAL["SEC_FG"],
                hover=PRIMARY_HOVER if active else _PAL["SEC_HOVER"],
                outline=PRIMARY if active else _PAL["SEC_BD"],
            ).pack(side="left", padx=(0, px(8)))

        # 2. 外观主题（浅色 / 深色 / 跟随系统）
        _section(tr("settings_theme_title"), desc=tr("settings_theme_desc"))
        th_row = tk.Frame(pad_in, bg=CARD)
        th_row.pack(anchor="w")
        cur_theme = str(state["cfg"].get("theme") or "light").strip().lower()
        if cur_theme not in SUPPORTED_THEMES:
            cur_theme = "light"

        def _choose_theme(mode: str) -> None:
            try:
                dlg.grab_release()
                dlg.destroy()
            except Exception:
                pass
            if mode != cur_theme:
                apply_theme(mode)

        for mode, lbl_key in (("light", "theme_light"), ("dark", "theme_dark"), ("system", "theme_system")):
            active = mode == cur_theme
            flat_btn(
                th_row,
                tr(lbl_key) + ("  ✓" if active else ""),
                lambda m=mode: _choose_theme(m),
                width=10,
                padx=12,
                pady=6,
                font=(FONT, 9, "bold" if active else "normal"),
                bg=PRIMARY if active else _PAL["SEC_BG"],
                fg="#ffffff" if active else _PAL["SEC_FG"],
                hover=PRIMARY_HOVER if active else _PAL["SEC_HOVER"],
                outline=PRIMARY if active else _PAL["SEC_BD"],
            ).pack(side="left", padx=(0, px(8)))

        # 3. 外部规则库（可编辑 rules_url + 保存 + 打开目录 + 启动自动检查）
        _section(tr("settings_rules_title"), desc=tr("settings_rules_desc"))
        tk.Label(pad_in, text=tr("settings_rules_url_label"), font=(FONT, 8), fg=TEXT, bg=CARD, anchor="w").pack(anchor="w")
        _desc_lbl(pad_in, tr("tip_rules_url"), pad_top=1, pad_bot=3)

        url_row = tk.Frame(pad_in, bg=CARD)
        url_row.pack(fill="x", pady=(px(3), px(4)))
        _init_url = (os.environ.get("AGYFIX_RULES_URL") or str(state["cfg"].get("rules_url") or "")).strip()
        url_var = tk.StringVar(value=_init_url)
        url_entry = tk.Entry(
            url_row,
            textvariable=url_var,
            font=(MONO, 8),
            bg=_PAL["INPUT_BG"],
            fg=_PAL["INPUT_FG"],
            insertbackground=_PAL["INPUT_FG"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=_PAL["INPUT_BD"],
            highlightcolor=PRIMARY,
        )
        url_entry.pack(side="left", fill="x", expand=True, ipady=px(4), padx=(0, px(6)))
        rules_url_state = {"val": _init_url}
        url_msg = tk.Label(pad_in, text="", font=(FONT, 8), fg=MUTED, bg=CARD, anchor="w")

        def _rules_status_text() -> str:
            n = external_rules_count()
            parts = [tr("settings_rules_path", path=RULES_FILE)]
            parts.append(tr("settings_rules_loaded", n=n) if n > 0 else tr("settings_rules_none"))
            if not rules_url_state["val"]:
                parts.append(tr("settings_rules_no_url"))
            return "\n".join(parts)

        def _save_rules_url() -> None:
            u = url_var.get().strip()
            if u and not u.lower().startswith("https://"):
                url_msg.configure(text=tr("settings_rules_bad_url"), fg=DANGER)
                return
            _save_pref("rules_url", u)
            rules_url_state["val"] = u
            url_msg.configure(text=tr("settings_rules_saved") if u else tr("settings_rules_cleared"), fg=OK)
            rules_stat.configure(text=_rules_status_text())
            rules_btn.configure(state="normal" if u else "disabled")

        flat_btn(
            url_row,
            tr("settings_rules_save"),
            _save_rules_url,
            width=0,
            padx=12,
            pady=4,
            bg=_PAL["SEC_BG"],
            fg=_PAL["SEC_FG"],
            hover=_PAL["SEC_HOVER"],
            outline=_PAL["SEC_BD"],
        ).pack(side="right")
        url_msg.pack(anchor="w")

        _toggle_row(pad_in, tr("settings_rules_auto"), "rules_auto_check", default=True, desc=tr("tip_rules_auto"))

        rules_row = tk.Frame(pad_in, bg=CARD)
        rules_row.pack(anchor="w", fill="x", pady=(px(6), 0))
        rules_stat = tk.Label(
            rules_row,
            text=_rules_status_text(),
            font=(MONO, 8),
            fg=MUTED,
            bg=CARD,
            anchor="nw",
            justify="left",
            wraplength=max(px(180), _dw - px(250)),
        )
        rules_stat.pack(side="left", fill="x", expand=True, padx=(0, px(8)))
        _rules_busy = {"on": False}

        def _check_rules_now() -> None:
            cur_u = rules_url_state["val"]
            if not cur_u or _rules_busy["on"]:
                return
            _rules_busy["on"] = True
            try:
                rules_btn.configure(state="disabled", text=tr("settings_rules_checking"))
            except Exception:
                pass
            log(tr("log_rules_fetch_start", url=cur_u), "info")

            def work() -> None:
                try:
                    err = fetch_rules_update(cur_u)
                except Exception as e:
                    err = f"{type(e).__name__}: {e}"

                def done() -> None:
                    _rules_busy["on"] = False
                    if err is None:
                        n, lines = load_and_apply_rules_file()
                        for ln in lines:
                            log(ln, "dim")
                        log(tr("log_rules_updated", n=n), "ok")
                        try:
                            rules_stat.configure(text=_rules_status_text())
                        except Exception:
                            pass
                        refresh_all()
                    else:
                        log(tr("log_rules_fetch_fail", err=err), "dim")
                    try:
                        rules_btn.configure(state="normal", text=tr("settings_rules_check"))
                    except Exception:
                        pass

                post(done)

            threading.Thread(target=work, daemon=True).start()

        rbtn_box = tk.Frame(rules_row, bg=CARD)
        rbtn_box.pack(side="right", anchor="n")
        rules_btn = flat_btn(
            rbtn_box,
            tr("settings_rules_check"),
            _check_rules_now,
            width=0,
            padx=11,
            pady=5,
            bg=_PAL["SEC_BG"],
            fg=_PAL["SEC_FG"],
            hover=_PAL["SEC_HOVER"],
            outline=_PAL["SEC_BD"],
            disabled_fg=GRAY,
        )
        rules_btn.pack(side="top", anchor="e")
        flat_btn(
            rbtn_box,
            tr("settings_rules_open_dir"),
            lambda: _open_folder(CFG_DIR),
            width=0,
            padx=11,
            pady=5,
            bg=_PAL["GHOST_BG"],
            fg=_PAL["GHOST_FG"],
            hover=_PAL["GHOST_HOVER"],
            outline=_PAL["GHOST_BD"],
        ).pack(side="top", anchor="e", pady=(px(5), 0))
        if not rules_url_state["val"]:
            rules_btn.configure(state="disabled")

        # 4. 扫描与安全策略
        _section(tr("settings_scan_title"))
        _toggle_row(pad_in, tr("settings_opt_auto_scan"), "auto_scan", default=True, desc=tr("tip_auto_scan"))
        _toggle_row(pad_in, tr("settings_opt_remember_win"), "remember_window", default=True, desc=tr("tip_remember_win"))
        _toggle_row(pad_in, tr("settings_opt_dynamic"), "dynamic_engine", default=True, desc=tr("tip_dynamic"))
        _toggle_row(pad_in, tr("settings_opt_auto_kill"), "auto_kill_locked", default=False, desc=tr("tip_auto_kill"))

        # 5. 备份与回滚
        _section(tr("settings_backup_title"))
        _toggle_row(pad_in, tr("settings_opt_undo_journal"), "undo_journal", default=True, desc=tr("tip_undo_journal"))
        bak_row = tk.Frame(pad_in, bg=CARD)
        bak_row.pack(anchor="w", pady=(px(7), 0))

        def _reset_paths():
            cfg = load_config()
            for t in TARGETS:
                cfg.pop(t.key, None)
            if os.environ.get("AGYFIX_SELFTEST") != "1":
                save_config(cfg)
            state["cfg"] = cfg
            state["paths"] = {t.key: resolve_path(t, cfg) for t in TARGETS}
            log(tr("settings_paths_reset_ok"), "info")
            try:
                dlg.destroy()
            except Exception:
                pass
            refresh_all()

        flat_btn(
            bak_row,
            tr("settings_btn_reset_paths"),
            _reset_paths,
            width=0,
            padx=12,
            pady=5,
            bg=_PAL["SEC_BG"],
            fg=_PAL["SEC_FG"],
            hover=_PAL["SEC_HOVER"],
            outline=_PAL["SEC_BD"],
        ).pack(side="left", padx=(0, px(8)))
        flat_btn(
            bak_row,
            tr("settings_btn_open_cfg"),
            lambda: _open_folder(CFG_DIR),
            width=0,
            padx=12,
            pady=5,
            bg=_PAL["GHOST_BG"],
            fg=_PAL["GHOST_FG"],
            hover=_PAL["GHOST_HOVER"],
            outline=_PAL["GHOST_BD"],
        ).pack(side="left")
        _desc_lbl(pad_in, tr("tip_reset_paths"), pad_top=4, pad_bot=2)

        # 6. 网络诊断超时
        _section(tr("settings_net_title"))
        net_row = tk.Frame(pad_in, bg=CARD)
        net_row.pack(anchor="w", pady=(px(5), 0))
        tk.Label(net_row, text=tr("settings_net_timeout"), font=(FONT, 9), fg=SUB, bg=CARD).pack(side="left", padx=(0, px(8)))
        cur_to = int(float(state["cfg"].get("net_timeout", 6)))
        to_btns = {}

        def _set_timeout(sec: int):
            _save_pref("net_timeout", sec)
            for s_v, b in to_btns.items():
                act = s_v == sec
                b.configure(
                    bg=PRIMARY if act else _PAL["SEC_BG"],
                    fg="#ffffff" if act else _PAL["SEC_FG"],
                    outline=PRIMARY if act else _PAL["SEC_BD"],
                    activebackground=PRIMARY_HOVER if act else _PAL["SEC_HOVER"],
                )

        for sec in (3, 6, 10):
            act = sec == cur_to
            b = flat_btn(
                net_row,
                f"{sec}s",
                lambda v=sec: _set_timeout(v),
                width=0,
                padx=12,
                pady=4,
                bg=PRIMARY if act else _PAL["SEC_BG"],
                fg="#ffffff" if act else _PAL["SEC_FG"],
                hover=PRIMARY_HOVER if act else _PAL["SEC_HOVER"],
                outline=PRIMARY if act else _PAL["SEC_BD"],
            )
            b.pack(side="left", padx=(0, px(6)))
            to_btns[sec] = b
        _desc_lbl(pad_in, tr("tip_net_timeout"), pad_top=4, pad_bot=2)

        # 8. 项目与更新
        _section(tr("settings_about_title"))
        tk.Label(
            pad_in,
            text=tr("settings_version_label", ver=APP_VERSION),
            font=(FONT, 9),
            fg=TEXT,
            bg=CARD,
            anchor="w",
        ).pack(anchor="w", pady=(px(2), px(2)))

        repo_row = tk.Frame(pad_in, bg=CARD)
        repo_row.pack(fill="x", pady=(0, px(8)))
        tk.Label(repo_row, text=tr("settings_repo_label"), font=(FONT, 9), fg=SUB, bg=CARD).pack(side="left")
        repo_link = tk.Label(
            repo_row,
            text=REPO_URL,
            font=(MONO, 8, "underline"),
            fg=PRIMARY,
            bg=CARD,
            cursor="hand2",
        )
        repo_link.pack(side="left", padx=(px(4), 0))
        repo_link.bind("<Button-1>", lambda _e: open_url_safe(REPO_URL))
        repo_link.bind("<Enter>", lambda _e: repo_link.configure(fg=PRIMARY_HOVER))
        repo_link.bind("<Leave>", lambda _e: repo_link.configure(fg=PRIMARY))

        upd_row = tk.Frame(pad_in, bg=CARD)
        upd_row.pack(fill="x", pady=(0, px(2)))
        upd_status = tk.Label(
            pad_in,
            text="",
            font=(FONT, 8),
            fg=SUB,
            bg=CARD,
            anchor="w",
            wraplength=wrap_w,
            justify="left",
        )
        upd_state = {"url": RELEASES_URL, "busy": False}

        def _open_release():
            open_url_safe(upd_state["url"])

        btn_dl = flat_btn(
            upd_row,
            tr("settings_open_release"),
            _open_release,
            primary=True,
            width=0,
            padx=12,
            pady=5,
        )

        def _do_check_update():
            if upd_state["busy"]:
                return
            upd_state["busy"] = True
            btn_upd.configure(state="disabled")
            try:
                btn_dl.pack_forget()
            except Exception:
                pass
            upd_status.configure(text=tr("settings_checking_update"), fg=SUB)
            _sync_s()

            def _bg():
                res = check_app_update(APP_VERSION)

                def _ui():
                    if not dlg.winfo_exists():
                        return
                    upd_state["busy"] = False
                    btn_upd.configure(state="normal")
                    if not res.get("ok"):
                        upd_status.configure(text=tr("settings_update_fail", err=res.get("error", "")), fg=DANGER)
                    elif res.get("has_update"):
                        upd_state["url"] = str(res.get("url") or RELEASES_URL)
                        upd_status.configure(
                            text=tr("settings_update_found", latest=res.get("latest", ""), cur=APP_VERSION),
                            fg=OK,
                        )
                        btn_dl.pack(side="left", padx=(px(8), 0))
                    else:
                        upd_status.configure(
                            text=tr("settings_update_latest", ver=res.get("latest") or APP_VERSION),
                            fg=OK,
                        )
                    _sync_s()

                post(_ui)

            threading.Thread(target=_bg, daemon=True).start()

        btn_upd = flat_btn(
            upd_row,
            tr("settings_check_update"),
            _do_check_update,
            width=0,
            padx=14,
            pady=5,
            bg=_PAL["SEC_BG"],
            fg=_PAL["SEC_FG"],
            hover=_PAL["SEC_HOVER"],
            outline=_PAL["SEC_BD"],
        )
        btn_upd.pack(side="left")
        _desc_lbl(pad_in, tr("tip_update"), pad_top=3, pad_bot=2)
        upd_status.pack(anchor="w", pady=(px(2), 0))

        tk.Label(
            pad_in,
            text=tr("settings_note", path=CFG_FILE),
            font=(MONO, 8),
            fg=MUTED,
            bg=CARD,
            anchor="w",
            wraplength=wrap_w,
            justify="left",
        ).pack(anchor="w", pady=(px(12), 0))

        tk.Frame(dlg, bg=_PAL["DIV"], height=1).pack(fill="x")
        bar = tk.Frame(dlg, bg=CARD)
        bar.pack(fill="x", padx=px(20), pady=(px(8), px(12)))
        flat_btn(
            bar,
            tr("settings_close"),
            lambda: dlg.destroy(),
            width=8,
            padx=16,
            pady=6,
            bg=_PAL["SEC_BG"],
            fg=_PAL["SEC_FG"],
            hover=_PAL["SEC_HOVER"],
            outline=_PAL["SEC_BD"],
        ).pack(side="right")

        try:
            dlg.update_idletasks()
            _sync_s()
            dlg.after(80, _sync_s)
            dlg.after(260, _sync_s)
            _rx, _ry = root.winfo_rootx(), root.winfo_rooty()
            _cx = max(0, (sw - _dw) // 2) if _rx < -1000 else max(0, min(sw - _dw, _rx + max(0, (root.winfo_width() - _dw) // 2)))
            _cy = max(0, (sh - _dh) // 3) if _ry < -1000 else max(0, min(sh - _dh, _ry + max(0, (root.winfo_height() - _dh) // 2)))
            _dx = -20000 if _silent_dlg else _cx
            _dy = -20000 if _silent_dlg else _cy
            dlg.geometry(f"{_dw}x{_dh}+{_dx}+{_dy}")
        except Exception:
            pass

        shot = os.environ.get("AGYFIX_SETTINGS_SHOT", "") if os.environ.get("AGYFIX_SELFTEST") == "1" else ""
        if os.environ.get("AGYFIX_AUDIT") == "1" and os.environ.get("AGYFIX_SELFTEST") == "1":
            def _audit_settings():
                try:
                    audit_widgets(dlg, "AUDIT_SETTINGS")
                except Exception as e:
                    print("AUDIT_SETTINGS_FAIL", e)
                try:
                    dlg.destroy()
                except Exception:
                    pass

            dlg.after(900, _audit_settings)
        elif shot:
            def _grab_settings():
                try:
                    from PIL import ImageGrab

                    dlg.update_idletasks()
                    dlg.update()
                    dlg.lift()
                    x, y = dlg.winfo_rootx(), dlg.winfo_rooty()
                    w, h = dlg.winfo_width(), dlg.winfo_height()
                    ImageGrab.grab(bbox=(x - 8, y - 36, x + w + 8, y + h + 8)).save(shot)
                    print("SETTINGS_SHOT_OK", shot)
                except Exception as e:
                    print("SETTINGS_SHOT_FAIL", e)
                try:
                    dlg.destroy()
                except Exception:
                    pass

            dlg.after(900, _grab_settings)

    # ---- 切换主题并重建界面 ----
    def apply_theme(pref: str) -> None:
        if pref not in SUPPORTED_THEMES:
            pref = "light"
        _apply_palette_globals(pref)
        cfg = load_config()
        cfg["theme"] = pref
        if os.environ.get("AGYFIX_SELFTEST") != "1":
            save_config(cfg)
        state["cfg"] = cfg
        root.configure(bg=BG)
        build_ui()
        for key in state["widgets"]:
            apply_card(state["analyses"].get(key), key)
        root.after(20, _layout_hero)
        log(tr("log_theme_switched"), "info")

    # ---- 切换语言并重建界面 ----
    def apply_language(code: str) -> None:
        set_language(code)
        cfg = load_config()
        cfg["lang"] = LANG
        if os.environ.get("AGYFIX_SELFTEST") != "1":
            save_config(cfg)
        state["cfg"] = cfg
        root.title(tr("app_title"))
        build_ui()
        for key in state["widgets"]:
            apply_card(state["analyses"].get(key), key)
        root.after(20, _layout_hero)
        log(tr("log_lang_switched"), "info")
        # 旧的分析结果是按旧语言生成的说明文字，切语言后重新分析一次
        if state["analyses"]:
            root.after(80, refresh_all)

    # ---- 免责声明弹窗 ----
    def _disclaimer_dialog(consent: bool = False, parent=None) -> bool:
        owner = parent if (parent is not None and parent.winfo_exists()) else root
        dlg = tk.Toplevel(owner, bg=CARD)
        dlg.title(tr("disc_heading_consent") if consent else tr("disc_title"))
        _silent_dlg = _silent_selftest and not os.environ.get("AGYFIX_DLG_SHOT")
        if _silent_dlg:
            try:
                dlg.attributes("-alpha", 0.0)
            except Exception:
                pass
        _dw = min(px(740 if consent else 760), sw - px(40))
        _dh = min(px(580 if consent else 620), sh - px(90))
        _dlg_x = -20000 if _silent_dlg else max(0, (sw - _dw) // 2)
        _dlg_y = -20000 if _silent_dlg else max(0, (sh - _dh) // 3)
        dlg.geometry(f"{_dw}x{_dh}+{_dlg_x}+{_dlg_y}")
        dlg.minsize(min(px(620 if consent else 640), sw - px(40)), min(px(460 if consent else 480), sh - px(90)))
        dlg.transient(owner)
        try:
            if not _silent_dlg:
                dlg.grab_set()
        except Exception:
            pass

        head = tk.Frame(dlg, bg=CARD)
        head.pack(fill="x", padx=px(20), pady=(px(16), px(6)))
        tk.Frame(head, bg=PRIMARY, width=px(4), height=px(22)).pack(side="left", padx=(0, px(10)))
        tk.Label(
            head,
            text=tr("disc_heading_consent") if consent else tr("disc_title"),
            font=(FONT, 13, "bold"),
            fg=TEXT,
            bg=CARD,
        ).pack(side="left")
        tk.Label(
            dlg,
            text=tr("disc_sub_consent") if consent else tr("disc_sub_view"),
            font=(FONT, 8),
            fg=SUB,
            bg=CARD,
            wraplength=max(px(280), _dw - px(48)),
            justify="left",
        ).pack(anchor="w", padx=px(20), pady=(0, px(10)))

        wrap = tk.Frame(dlg, bg=_PAL["PATH_BG"], highlightthickness=1, highlightbackground=BORDER)
        wrap.pack(fill="both", expand=True, padx=px(20))
        txt = tk.Text(
            wrap,
            wrap="word",
            font=(FONT, 9),
            bg=_PAL["PATH_BG"],
            fg=_PAL["DETAIL"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=px(14),
            pady=px(12),
            spacing1=px(3),
            spacing3=px(8 if consent else 5),
            cursor="arrow",
            height=8,
            width=20,
        )
        dsb = _SlimSB(wrap, command=txt.yview, bg=_PAL["PATH_BG"], track=_PAL["DIV"], thumb=MUTED)
        dsb.pack(side="right", fill="y", padx=(px(6), px(6)))
        txt.pack(side="left", fill="both", expand=True)
        txt.configure(yscrollcommand=dsb.set)
        body_text = tr("disc_brief_body") if consent else disclaimer_text()
        try:
            dlg.update_idletasks()
            dlg.update()
            _f9 = tkfont.Font(font=(FONT, 9))
            _f9b = tkfont.Font(font=(FONT, 9, "bold"))
            _avail = txt.winfo_width() - px(34)
            if _avail < px(180):
                _avail = px(600)
            _toks_re = re.compile(r"[A-Za-z0-9_./:+@#%=\-]+|\s+|.", re.S)
            _out_lines = []
            for _para in body_text.split("\n"):
                if not _para.strip():
                    _out_lines.append("")
                    continue
                _cur = ""
                _m_hdr = re.match(r"^\d+\.\s*[^：:]+[：:]", _para) if consent else None
                _hdr_end = _m_hdr.end() if _m_hdr else 0
                _pos = 0
                for _tok in _toks_re.findall(_para):
                    if _tok.isspace():
                        _pos += len(_tok)
                        if _cur:
                            _cur += " "
                        continue
                    _trial = _cur + _tok
                    _meas_f = _f9b if (consent and _pos < _hdr_end) else _f9
                    if _meas_f.measure(_trial) <= _avail or not _cur:
                        _cur = _trial
                    else:
                        _out_lines.append(_cur.rstrip())
                        _cur = _tok
                    _pos += len(_tok)
                if _cur:
                    _out_lines.append(_cur.rstrip())
            txt.configure(wrap="none")
            txt.insert("1.0", "\n".join(_out_lines))
        except Exception:
            txt.insert("1.0", body_text)
        if consent:
            try:
                txt.tag_configure("hdr", font=(FONT, 9, "bold"), foreground=TEXT)
                for _li in range(1, int(txt.index("end-1c").split(".")[0]) + 1):
                    _line = txt.get(f"{_li}.0", f"{_li}.end")
                    _m = re.match(r"^(\d+\.\s*[^：:]+[：:])", _line)
                    if _m:
                        txt.tag_add("hdr", f"{_li}.0", f"{_li}.{_m.end(1)}")
            except Exception:
                pass
        txt.configure(state="disabled")

        result = {"ok": not consent}

        def _closed():
            result["ok"] = False
            dlg.destroy()

        dlg.protocol("WM_DELETE_WINDOW", _closed)

        if consent:
            agree_var = tk.BooleanVar(value=False)
            chk_row = tk.Frame(dlg, bg=CARD)
            chk_row.pack(fill="x", padx=px(20), pady=(px(10), px(2)))

            bar = tk.Frame(dlg, bg=CARD)
            bar.pack(fill="x", padx=px(20), pady=(px(10), px(14)))

            def _agree():
                if not agree_var.get():
                    return
                result["ok"] = True
                dlg.destroy()

            def _view_full():
                _disclaimer_dialog(consent=False, parent=dlg)
                if dlg.winfo_exists() and not _silent_dlg:
                    try:
                        dlg.lift()
                        dlg.grab_set()
                        dlg.focus_force()
                    except Exception:
                        pass

            btn_full = flat_btn(
                bar, tr("disc_view_full"), _view_full, width=0, padx=14, pady=7,
                bg=_PAL["SEC_BG"], fg=_PAL["SEC_FG"], hover=_PAL["SEC_HOVER"], outline=_PAL["SEC_BD"],
            )
            btn_full.pack(side="left")

            _dis_bg = _PAL["DIV"]
            _dis_fg = MUTED
            btn_agree = flat_btn(
                bar, tr("disc_agree"), _agree, primary=True, width=0, padx=16, pady=7,
                bg=_dis_bg, fg=_dis_fg, hover=_dis_bg,
            )
            btn_agree.configure(font=(FONT, 9, "bold"), state="disabled")
            btn_agree.pack(side="right")

            btn_decline = flat_btn(
                bar, tr("disc_decline"), _closed, width=0, padx=14, pady=7,
                bg=_PAL["SEC_BG"], fg=_PAL["SEC_FG"], hover=_PAL["SEC_HOVER"], outline=_PAL["SEC_BD"],
            )
            btn_decline.pack(side="right", padx=(0, px(10)))

            def _toggle_agree():
                if agree_var.get():
                    btn_agree.configure(state="normal", bg=PRIMARY, fg="#ffffff", activebackground=PRIMARY_HOVER)
                else:
                    btn_agree.configure(state="disabled", bg=_dis_bg, fg=_dis_fg, activebackground=_dis_bg)

            chk = tk.Checkbutton(
                chk_row,
                text=tr("disc_brief_check"),
                variable=agree_var,
                command=_toggle_agree,
                font=(FONT, 9),
                fg=TEXT,
                bg=CARD,
                activebackground=CARD,
                activeforeground=TEXT,
                selectcolor=_PAL["INPUT_BG"],
                highlightthickness=0,
                bd=0,
                anchor="w",
                justify="left",
                wraplength=max(px(280), _dw - px(64)),
                cursor="hand2",
            )
            chk.pack(anchor="w")
        else:
            bar = tk.Frame(dlg, bg=CARD)
            bar.pack(fill="x", padx=px(20), pady=px(14))
            btn_close = flat_btn(bar, tr("disc_close"), _closed, primary=True, width=10, padx=16, pady=7)
            btn_close.pack(side="right")

        shot = os.environ.get("AGYFIX_DLG_SHOT", "") if os.environ.get("AGYFIX_SELFTEST") == "1" else ""
        if os.environ.get("AGYFIX_AUDIT") == "1" and os.environ.get("AGYFIX_SELFTEST") == "1":
            def _audit_dlg():
                _tag = "AUDIT_DLG" if consent else "AUDIT_DLG_FULL"
                try:
                    audit_widgets(dlg, _tag)
                    _items = [k for k in bar.winfo_children() if k.winfo_ismapped()]
                    _items.sort(key=lambda w: w.winfo_rootx())
                    _ov = False
                    for _i in range(len(_items) - 1):
                        if _items[_i].winfo_rootx() + _items[_i].winfo_width() > _items[_i + 1].winfo_rootx() + 1:
                            _ov = True
                    print(f"{_tag}_BAR overlap={_ov}")
                except Exception as e:
                    print(f"{_tag}_FAIL", e)
                result["ok"] = True
                try:
                    dlg.destroy()
                except Exception:
                    pass

            dlg.after(800, _audit_dlg)
        elif shot:
            def _grab_dlg():
                try:
                    from PIL import ImageGrab

                    dlg.update_idletasks()
                    dlg.update()
                    dlg.lift()
                    x, y = dlg.winfo_rootx(), dlg.winfo_rooty()
                    w, h = dlg.winfo_width(), dlg.winfo_height()
                    ImageGrab.grab(bbox=(x - 8, y - 36, x + w + 8, y + h + 8)).save(shot)
                    print("DLG_SHOT_OK", shot)
                except Exception as e:
                    print("DLG_SHOT_FAIL", e)
                result["ok"] = True
                dlg.destroy()

            dlg.after(1100, _grab_dlg)

        dlg.wait_window()
        return result["ok"]

    def show_disclaimer() -> None:
        _disclaimer_dialog(consent=False)

    # 首次运行：必须滚动读完并同意免责声明，否则退出
    if (
        os.environ.get("AGYFIX_SELFTEST") != "1"
        and state["cfg"].get("disclaimer_ok") != DISCLAIMER_VERSION
    ):
        root.update_idletasks()
        if not _disclaimer_dialog(consent=True):
            try:
                root.destroy()
            except Exception:
                pass
            return 0
        cfg = load_config()
        cfg["disclaimer_ok"] = DISCLAIMER_VERSION
        save_config(cfg)
        state["cfg"] = cfg

    # 启动
    root.after(60, drain)
    build_ui()
    root.bind_all("<MouseWheel>", _on_mousewheel)
    root.after(20, _layout_hero)

    def _resync_loop():
        """内容尺寸变化时按缓存键轻柔同步滚动区，避免无意义重绘造成闪烁。"""
        try:
            fn = W.get("_sync_scroll")
            if fn:
                fn()
        except Exception:
            pass
        try:
            root.after(600, _resync_loop)
        except Exception:
            pass

    root.after(600, _resync_loop)
    log(tr("log_startup"), "dim")
    log(tr("log_startup_tip"), "dim")
    if _rules_lines:
        for _ln in _rules_lines:
            log(_ln, "dim")
    if _n_rules:
        log(tr("log_rules_loaded", n=_n_rules, path=RULES_FILE), "dim")
    _rules_url = (os.environ.get("AGYFIX_RULES_URL") or str(_cfg0.get("rules_url") or "")).strip()
    if _rules_url and bool(_cfg0.get("rules_auto_check", True)):

        def _rules_bg() -> None:
            try:
                err = fetch_rules_update(_rules_url)
            except Exception as e:
                err = f"{type(e).__name__}: {e}"

            def _rules_done() -> None:
                if err is None:
                    n, lines = load_and_apply_rules_file()
                    for ln in lines:
                        log(ln, "dim")
                    log(tr("log_rules_updated", n=n), "ok")
                    refresh_all()
                else:
                    log(tr("log_rules_fetch_fail", err=err), "dim")

            post(_rules_done)

        threading.Thread(target=_rules_bg, daemon=True).start()
    if bool(_cfg0.get("auto_scan", True)) or os.environ.get("AGYFIX_SELFTEST") == "1":
        root.after(80, refresh_all)
    elif os.environ.get("AGYFIX_SETTINGS_TEST") == "1":
        root.after(250, lambda: open_settings())
    if os.environ.get("AGYFIX_SELFTEST") == "1":
        if os.environ.get("AGYFIX_FEEDBACK_TEST") == "1":
            root.after(250, lambda: _show_feedback_dialog("- Antigravity Manager v2.42.0: No known gate signature"))
        if os.environ.get("AGYFIX_DLG_TEST") == "1":
            _dmode = (os.environ.get("AGYFIX_DLG_MODE") or "consent").strip().lower()
            if _dmode == "full":
                root.after(250, lambda: _disclaimer_dialog(consent=False))
            elif _dmode == "both":
                root.after(250, lambda: (_disclaimer_dialog(consent=True), _disclaimer_dialog(consent=False)))
            else:
                root.after(250, lambda: _disclaimer_dialog(consent=True))
        if os.environ.get("AGYFIX_SWITCH_TEST"):
            root.after(2400, lambda: apply_language(os.environ.get("AGYFIX_SWITCH_TEST", "en") or "en"))
        shot = os.environ.get("AGYFIX_SHOT", "")
        if not shot and os.environ.get("AGYFIX_AUDIT") != "1":
            root.withdraw()

        def _selftest_close():
            if os.environ.get("AGYFIX_AUDIT") == "1":
                audit_widgets(root, "AUDIT")
                # hero 文字与右侧按钮是否重叠
                try:
                    hero = W.get("hero")
                    if hero is not None:
                        sub = W.get("hero_sub_item")
                        ref = W.get("btn_refresh")
                        if sub is not None and ref is not None:
                            bb = hero.bbox(sub)
                            rx = ref.winfo_rootx() - hero.winfo_rootx()
                            print(
                                "AUDIT_HERO sub_right=%s btn_left=%s overlap=%s sub=%r"
                                % (bb[2] if bb else -1, rx, bool(bb and bb[2] > rx), hero.itemcget(sub, "text"))
                            )
                except Exception as e:
                    print("AUDIT_HERO_FAIL", e)
            if shot:
                try:
                    from PIL import ImageGrab

                    root.update_idletasks()
                    root.update()
                    if os.environ.get("AGYFIX_SCROLL_BOTTOM") == "1":
                        _cv = W.get("scroll_canvas")
                        if _cv is not None:
                            _cv.yview_moveto(1.0)
                            root.update_idletasks()
                            root.update()
                    print(
                        "SCROLL",
                        W.get("scroll_need"),
                        W.get("scroll_canvas").cget("scrollregion") if W.get("scroll_canvas") is not None else "-",
                    )
                    try:
                        import ctypes

                        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
                        ImageGrab.grab(window=hwnd).save(shot)
                    except Exception:
                        x, y = root.winfo_rootx(), root.winfo_rooty()
                        w, h = root.winfo_width(), root.winfo_height()
                        ImageGrab.grab(bbox=(x - 8, y - 40, x + w + 8, y + h + 8)).save(shot)
                    print("SHOT_OK", shot)
                    fs = os.environ.get("AGYFIX_FRAME_SHOT", "")
                    if fs:
                        try:
                            import ctypes
                            from ctypes import wintypes

                            hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
                            rect = wintypes.RECT()
                            ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
                            ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom)).save(fs)
                            print("FRAME_SHOT_OK", fs)
                        except Exception as fe:
                            print("FRAME_SHOT_FAIL", fe)
                except Exception as e:
                    print("SHOT_FAIL", e)
            print("SELFTEST_GUI_OK")
            root.destroy()

        _delay = 2500
        if os.environ.get("AGYFIX_DLG_TEST") == "1":
            _delay = 3600
        if shot:
            _delay = 3400
        if os.environ.get("AGYFIX_SETTINGS_TEST") == "1":
            _delay = 5800
        if os.environ.get("AGYFIX_SWITCH_TEST"):
            _delay = 4600
        root.after(_delay, _selftest_close)
    root.mainloop()
    return 0


def main() -> int:
    if "--version" in sys.argv:
        try:
            print(APP_VERSION)
        except Exception:
            pass
        return 0
    # 可选：--lang en / --lang=zh 强制指定本次界面语言
    for i, arg in enumerate(sys.argv):
        if arg == "--lang" and i + 1 < len(sys.argv):
            os.environ["AGYFIX_LANG"] = sys.argv[i + 1]
        elif arg.startswith("--lang="):
            os.environ["AGYFIX_LANG"] = arg.split("=", 1)[1]
    if os.environ.get("AGYFIX_SELFTEST") != "1":
        if not acquire_single_instance():
            return 0
    try:
        return run_gui()
    except Exception as e:
        try:
            import tkinter.messagebox as mb

            mb.showerror(tr("msg_startup_fail"), f"{type(e).__name__}: {e}\n\n{traceback.format_exc(limit=5)}")
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
