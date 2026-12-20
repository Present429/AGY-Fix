# AGY Fix Disclaimer and Terms of Use

> Version: v2 · Effective Date: 2026-12-20 · Published in sync with `DISCLAIMER_EN.md` and the in-app Disclaimer dialog.
> Using this software constitutes full acceptance of all terms below.

---

AGY Fix Disclaimer and Terms of Use (v2)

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
12.5 By installing, launching, or running the Software (portable, installed, or source code), clicking "I have read and agree", or invoking fix, restore, or rules-update actions, you confirm that you have read, understood, and accepted all provisions of this Disclaimer. If you disagree, please exit and uninstall the Software immediately.
