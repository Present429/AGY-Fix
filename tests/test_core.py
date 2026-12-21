"""Core logic test for AGYFix (no GUI)."""

import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import AGYFix as fix


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    ok = True
    logs = []
    log = lambda m, tag="debug": logs.append((tag, m))

    print("== discovery & version ==")
    for t in fix.TARGETS:
        found = fix.discover_target_files(t)
        print(f"  {t.key:8s}: discovered={len(found)} top={found[0] if found else '-'}")
        if t.kind in ("manager", "agy"):
            ok &= bool(found)
    for t in fix.TARGETS:
        p = fix.resolve_path(t, fix.load_config())
        v = fix.read_target_version(t, p)
        print(f"  {t.key:8s}: version={v!r}")

    print("\n== live targets ==")
    expect_patched = {"manager", "agy"}
    for t in fix.TARGETS:
        p = fix.resolve_path(t, fix.load_config())
        a = fix.analyze_target(t, p)
        print(f"  {t.key:8s}: status={a.status} detail={a.detail or a.reason} size={a.size} locked={a.locked}")
        if t.key in expect_patched:
            ok &= a.status == "patched"

    tmp = tempfile.mkdtemp(prefix="agyfix_test_")
    try:
        # ---- manager: synthetic >=2.41 build ----
        t = fix.TARGETS[0]
        sig = bytes.fromhex("807808007447488b94248800000048895060488b94249000000048895068")
        m = os.path.join(tmp, "language_server.exe")
        blob = bytearray(4096) + sig + bytearray(4096)
        open(m, "wb").write(blob)
        h0 = sha(m)
        a = fix.analyze_target(t, m)
        print(f"\n== manager synthetic: before={a.status} {a.detail}")
        ok &= a.status == "unpatched"
        written, err = fix.patch_target(t, m, log)
        a2 = fix.analyze_target(t, m)
        print(f"  patch: written={written} err={err} after={a2.status} {a2.detail}")
        ok &= written and err is None and a2.status == "patched"
        err3 = fix.restore_target(t, m, log)
        print(f"  restore: err={err3} sha_identical={sha(m) == h0}")
        ok &= err3 is None and sha(m) == h0

        # duplicated gate instance -> patch ALL
        dup = os.path.join(tmp, "dup.exe")
        open(dup, "wb").write(bytes(blob) + b"\x00" + sig)
        h0 = sha(dup)
        ad = fix.analyze_target(t, dup)
        print(f"  duplicated gate: status={ad.status} plan={len(ad.plan)}")
        ok &= ad.status == "unpatched" and len(ad.plan) == 2
        written, err = fix.patch_target(t, dup, log)
        ad2 = fix.analyze_target(t, dup)
        ok &= written and err is None and ad2.status == "patched"
        err3 = fix.restore_target(t, dup, log)
        ok &= err3 is None and sha(dup) == h0

        # half-patched copy -> complete remaining
        mix = os.path.join(tmp, "mix.exe")
        fix_a = bytes.fromhex("c64008019090") + sig[6:]
        open(mix, "wb").write(bytes(blob) + b"\x00" + fix_a)
        am = fix.analyze_target(t, mix)
        print(f"  half-patched copy: status={am.status} plan={len(am.plan)}")
        ok &= am.status == "unpatched" and len(am.plan) == 1
        written, err = fix.patch_target(t, mix, log)
        am2 = fix.analyze_target(t, mix)
        ok &= written and err is None and am2.status == "patched"

        # ---- agy: real pristine 1.6.1 from .agybak ----
        t = fix.TARGETS[1]
        real = fix.resolve_path(t, fix.load_config())
        bak = real + t.backup_ext
        copy = os.path.join(tmp, "agy.exe")
        shutil.copy2(bak, copy)
        h0 = sha(copy)
        a = fix.analyze_target(t, copy)
        print(f"\n== agy pristine copy: before={a.status} plan={len(a.plan)} {a.detail}")
        ok &= a.status == "unpatched"
        written, err = fix.patch_target(t, copy, log)
        a2 = fix.analyze_target(t, copy)
        print(f"  patch: written={written} err={err} after={a2.status} {a2.detail}")
        ok &= written and err is None and a2.status == "patched"
        written2, err2 = fix.patch_target(t, copy, log)
        print(f"  re-patch: written={written2} err={err2}")
        ok &= not written2 and err2 is None
        err3 = fix.restore_target(t, copy, log)
        a3 = fix.analyze_target(t, copy)
        print(f"  restore: err={err3} after={a3.status} sha_identical={sha(copy) == h0}")
        ok &= err3 is None and a3.status == "unpatched" and sha(copy) == h0

        # ---- IDE main.js (synthetic) ----
        t = next(x for x in fix.TARGETS if x.kind == "ide")
        p_ide = os.path.join(tmp, "main.js")
        src_ide = b"function x(){return (resetIsTierGCPTos(),this.a.b.isGoogleInternal)}"
        open(p_ide, "wb").write(src_ide)
        h0 = sha(p_ide)
        a = fix.analyze_target(t, p_ide)
        print(f"\n== ide main.js synthetic: before={a.status} {a.detail}")
        ok &= a.status == "unpatched" and len(a.js_plan) == 1
        written, err = fix.patch_target(t, p_ide, log)
        a2 = fix.analyze_target(t, p_ide)
        data = open(p_ide, "rb").read()
        print(f"  patch: written={written} err={err} after={a2.status} {a2.detail}")
        ok &= written and err is None and a2.status == "patched" and b"resetIsTierGCPTos(),true" in data
        written2, err2 = fix.patch_target(t, p_ide, log)
        print(f"  re-patch: written={written2} err={err2}")
        ok &= not written2 and err2 is None
        err3 = fix.restore_target(t, p_ide, log)
        a3 = fix.analyze_target(t, p_ide)
        print(f"  restore: err={err3} after={a3.status} sha_identical={sha(p_ide) == h0}")
        ok &= err3 is None and a3.status == "unpatched" and sha(p_ide) == h0

        # ---- VS Code extension.js legacy form (synthetic) ----
        t = next(x for x in fix.TARGETS if x.kind == "vscode")
        p_v = os.path.join(tmp, "extension.js")
        src_v = (
            b"a;outputChannel.appendLine('[INSTALL] Checking Antigravity releases...');b;"
            b"const isChannelChanged = manifestFetched && lastInstalledUrl !== releaseBaseUrl;c;"
        )
        open(p_v, "wb").write(src_v)
        h0 = sha(p_v)
        a = fix.analyze_target(t, p_v)
        print(f"\n== vscode extension.js synthetic: before={a.status} rules={len(a.js_plan)} {a.detail}")
        ok &= a.status == "unpatched" and len(a.js_plan) == 2
        written, err = fix.patch_target(t, p_v, log)
        a2 = fix.analyze_target(t, p_v)
        data = open(p_v, "rb").read()
        print(f"  patch: written={written} err={err} after={a2.status} {a2.detail}")
        ok &= (
            written and err is None and a2.status == "patched"
            and b"[INSTALL] Existing binary found at " in data
            and b"const isChannelChanged = false;" in data
        )
        written2, err2 = fix.patch_target(t, p_v, log)
        print(f"  re-patch: written={written2} err={err2}")
        ok &= not written2 and err2 is None
        err3 = fix.restore_target(t, p_v, log)
        a3 = fix.analyze_target(t, p_v)
        print(f"  restore: err={err3} after={a3.status} sha_identical={sha(p_v) == h0}")
        ok &= err3 is None and a3.status == "unpatched" and sha(p_v) == h0

        # ---- VS Code extension.js 1.14+ synthetic (injected early-return guard) ----
        t = next(x for x in fix.TARGETS if x.kind == "vscode")
        p_v2 = os.path.join(tmp, "extension_114.js")
        src_v2 = (
            b"async function ud(a){var b=f.asyncContextStart(),c=b();try{"
            b"let {context:h,outputChannel:m}=a;"
            b"let ha=t!=null?t:Ac(),ta=(0,pa.dirname)(ha);d=!1;x()"
            b"}finally{c()}}"
        )
        open(p_v2, "wb").write(src_v2)
        h0 = sha(p_v2)
        a = fix.analyze_target(t, p_v2)
        print(f"\n== vscode extension.js 1.14 synthetic: before={a.status} rules={len(a.js_plan)} {a.detail}")
        ok &= a.status == "unpatched" and len(a.js_plan) == 1
        written, err = fix.patch_target(t, p_v2, log)
        a2 = fix.analyze_target(t, p_v2)
        data = open(p_v2, "rb").read()
        print(f"  patch: written={written} err={err} after={a2.status} {a2.detail}")
        ok &= (
            written and err is None and a2.status == "patched"
            and b'[INSTALL] Existing binary found at "+ha+"' in data
            and b"return ha}" in data
        )
        written2, err2 = fix.patch_target(t, p_v2, log)
        print(f"  re-patch: written={written2} err={err2}")
        ok &= not written2 and err2 is None
        err3 = fix.restore_target(t, p_v2, log)
        a3 = fix.analyze_target(t, p_v2)
        print(f"  restore: err={err3} after={a3.status} sha_identical={sha(p_v2) == h0}")
        ok &= err3 is None and a3.status == "unpatched" and sha(p_v2) == h0

        # real extension 1.14.0: must be recognized (unpatched / patched), never unknown
        real_v = fix.resolve_path(t, fix.load_config())
        if real_v and os.path.isfile(real_v):
            av = fix.analyze_target(t, real_v)
            print(f"\n== real extension 1.14.0: status={av.status} ver={av.version} detail={av.detail or av.reason}")
            ok &= av.status in ("unpatched", "patched") and av.version.startswith("1.")

        # ---- VS Code extension.js generic form (identifier-agnostic anchor + context validation) ----
        t = next(x for x in fix.TARGETS if x.kind == "vscode")
        p_g = os.path.join(tmp, "extension_generic.js")
        src_g = (
            b'var config={targetPathOverride:"u"};async function install(a){'
            b"let {context:h,outputChannel:m}=a;"
            b"if(!(0,qf.existsSync)(somePath))throw 0;"
            b"let zz=q!=null?q:Ld(),ww=(0,zx.dirname)(zz);"
            b"doWork(zz);"
            + b'm.appendLine("[INSTALL] Initializing update check.");'
            + b"y" * 6900
            + b"outputChannel.appendLine('[INSTALL] Checking Antigravity releases...');"
            + b"return zz}"
        )
        open(p_g, "wb").write(src_g)
        h0 = sha(p_g)
        a = fix.analyze_target(t, p_g)
        print(f"\n== vscode extension.js generic synthetic: before={a.status} rules={len(a.js_plan)} {a.detail}")
        ok &= a.status == "unpatched" and len(a.js_plan) == 1
        ok &= a.js_plan[0][0].name == "通用安装守卫（已装且已备份则跳过下载）"
        written, err = fix.patch_target(t, p_g, log)
        data = open(p_g, "rb").read()
        a2 = fix.analyze_target(t, p_g)
        print(f"  patch: written={written} err={err} after={a2.status} {a2.detail}")
        ok &= (
            written and err is None and a2.status == "patched"
            and b'if((0,qf.existsSync)(zz)&&(0,qf.existsSync)(zz+".agybak")){return zz}' in data
        )
        node = shutil.which("node")
        if node:
            r = subprocess.run([node, "--check", p_g], capture_output=True, timeout=30)
            print(f"  node --check (patched): rc={r.returncode}")
            ok &= r.returncode == 0
        written2, err2 = fix.patch_target(t, p_g, log)
        print(f"  re-patch: written={written2} err={err2}")
        ok &= not written2 and err2 is None
        err3 = fix.restore_target(t, p_g, log)
        a3 = fix.analyze_target(t, p_g)
        print(f"  restore: err={err3} after={a3.status} sha_identical={sha(p_g) == h0}")
        ok &= err3 is None and a3.status == "unpatched" and sha(p_g) == h0

        # 负样本：缺任一上下文字符串 → 通用规则不命中，保持 unknown（拒绝写入）语义
        for tag, neg in (
            ("no targetPathOverride", src_g.replace(b'targetPathOverride:"u"', b'someKey:"u"')),
            ("no update-check ctx", src_g.replace(b"Initializing update check.", b"Initializing other check.")),
        ):
            p_n = os.path.join(tmp, "extension_neg.js")
            open(p_n, "wb").write(neg)
            an = fix.analyze_target(t, p_n)
            print(f"  negative ({tag}): status={an.status}")
            ok &= an.status == "unknown" and not an.js_plan

        # ---- agy dynamic: tampered 1.6.1 pristine copy (static inline sig broken) ----
        # 注：真实 .old（1.5.22）并非全 pristine——0x2e00c20 处残留一条已被旧形态补丁
        # 打过的门禁（48 85 c0 90 0f 85 = 旧形态 fix 的精确形状）；只篡改内联签名尾部
        # 会先命中那条静态 patched 模式而轮不到动态引擎。故用已验证 pristine（基线
        # patch/restore sha 往返一致）的 1.6.1 .agybak 做本测试。
        t = fix.TARGETS[1]
        real = fix.resolve_path(t, fix.load_config())
        bak = real + t.backup_ext
        old = ""
        for cand in sorted(glob.glob(os.path.join(os.path.dirname(real), "agy.exe*.old")), reverse=True):
            old = cand
            break
        p_dyn = os.path.join(tmp, "agy_dyn.exe")
        tampered = False
        if os.path.isfile(bak):
            shutil.copy2(bak, p_dyn)
            with open(p_dyn, "r+b") as f:
                f.seek(0x4043C1E)
                gate_tail = f.read(3)
                ok &= gate_tail == bytes.fromhex("4889c8")  # 门禁后的 mov rax,rcx（版本漂移则 FAIL）
                tampered = gate_tail == bytes.fromhex("4889c8")
                if tampered:
                    f.seek(0x4043C1E)
                    f.write(bytes.fromhex("4889c1"))  # 篡改 → 静态内联签名失效
        if tampered:
            h0 = sha(p_dyn)
            a = fix.analyze_target(t, p_dyn)
            print(f"\n== agy dynamic (tampered 1.6.1): before={a.status} dynamic={a.dynamic} plan={len(a.plan)} {a.detail}")
            ok &= a.status == "unpatched" and a.dynamic and len(a.plan) == 1
            g, off, _ms = a.plan[0]
            ok &= off == 0x4043C14 and g.fix == bytes.fromhex("4885c990") and "动态" in g.name
            written, err = fix.patch_target(t, p_dyn, log)
            a2 = fix.analyze_target(t, p_dyn)
            print(f"  patch: written={written} err={err} after={a2.status} dynamic={a2.dynamic} {a2.detail}")
            ok &= written and err is None and a2.status == "patched" and a2.dynamic
            written2, err2 = fix.patch_target(t, p_dyn, log)
            print(f"  re-patch: written={written2} err={err2}")
            ok &= not written2 and err2 is None
            err3 = fix.restore_target(t, p_dyn, log)
            print(f"  restore: err={err3} sha_identical={sha(p_dyn) == h0}")
            ok &= err3 is None and sha(p_dyn) == h0

        # ---- agy dynamic direct: untampered copies, locator hits the same write offset ----
        for src_path, gate_off in ((old, 0x2E42CD2), (bak, 0x4043C14)):
            if not src_path or not os.path.isfile(src_path):
                continue
            p_dir = os.path.join(tmp, os.path.basename(src_path) + ".direct")
            shutil.copy2(src_path, p_dir)
            with open(p_dir, "rb") as f:
                data = f.read()
            dyn = fix.dynamic_analyze_binary(fix.Analysis(target=t, path=p_dir), data)
            offs = sorted(m.start() for gg in (dyn or []) for m in gg.sig.finditer(data))
            print(f"\n== agy dynamic direct on {os.path.basename(src_path)}: gates={len(dyn or [])} sig_offs={[hex(x) for x in offs]}")
            ok &= dyn is not None and gate_off in offs

        # ---- manager dynamic: reverse-engineered pristine + tampered token store ----
        t = fix.TARGETS[0]
        real_m = fix.resolve_path(t, fix.load_config())
        if real_m and os.path.isfile(real_m):
            p_m = os.path.join(tmp, "language_server_dyn.exe")
            shutil.copy2(real_m, p_m)
            ready = False
            with open(p_m, "r+b") as f:
                f.seek(0x25350A1)
                cur = f.read(6)
                ok &= cur == bytes.fromhex("c64008019090")  # 现网为补丁态（版本漂移则 FAIL）
                if cur == bytes.fromhex("c64008019090"):
                    f.seek(0x25350A1)
                    f.write(bytes.fromhex("807808007447"))  # 反推 pristine
                    f.seek(0x25350AF)
                    store = f.read(4)
                    ok &= store == bytes.fromhex("48895060")
                    ready = store == bytes.fromhex("48895060")
            if ready:
                # 反推正确性旁证：pristine 副本应命中静态双槽签名（plan=1）
                a_pre = fix.analyze_target(t, p_m)
                ok &= a_pre.status == "unpatched" and len(a_pre.plan) == 1
                with open(p_m, "r+b") as f:
                    f.seek(0x25350AF)
                    f.write(bytes.fromhex("48895860"))  # 篡改 token store → 静态双槽签名失效
                h0 = sha(p_m)
                a = fix.analyze_target(t, p_m)
                print(f"\n== manager dynamic (tampered): before={a.status} dynamic={a.dynamic} plan={len(a.plan)} {a.detail}")
                ok &= a.status == "unpatched" and a.dynamic and len(a.plan) == 1
                g, off, _ms = a.plan[0]
                ok &= off == 0x25350A1 and g.fix == bytes.fromhex("c64008019090") and "动态" in g.name
                written, err = fix.patch_target(t, p_m, log)
                a2 = fix.analyze_target(t, p_m)
                print(f"  patch: written={written} err={err} after={a2.status} dynamic={a2.dynamic} {a2.detail}")
                ok &= written and err is None and a2.status == "patched" and a2.dynamic
                err3 = fix.restore_target(t, p_m, log)
                print(f"  restore: err={err3} sha_identical={sha(p_m) == h0}")
                ok &= err3 is None and sha(p_m) == h0

        # ---- external rules.json: valid entries active / bad regex skipped / invalid JSON ignored ----
        print("\n== external rules.json ==")
        rp = os.path.join(tmp, "rules.json")
        open(rp, "w", encoding="utf-8").write(
            json.dumps(
                {
                    "$schema": "agyfix-rules-1",
                    "binary_gates": [
                        {
                            "target": "manager",
                            "name": "ext 旧编码",
                            "sig": r"\x80\x78\x08\x00\x74.",
                            "patched": r"\xc6\x40\x08\x01\x90\x90",
                            "fix": "c64008019090",
                            "offset": 0,
                        },
                        {"target": "agy", "name": "ext broken", "sig": "(unclosed", "patched": "x", "fix": "90"},
                    ],
                    "js_rules": [
                        {
                            "target": "vscode",
                            "name": "ext-js 规则",
                            "pat": r"MARKER_A\(",
                            "done": "MARKER_A_PATCHED",
                            "repl": "MARKER_A_PATCHED",
                            "keep_anchor": False,
                        }
                    ],
                },
                ensure_ascii=False,
            )
        )
        n, lines = fix.load_and_apply_rules_file(rp)
        print(f"  valid+invalid mix: n={n} skipped={len(lines)}")
        ok &= n == 2 and len(lines) == 1
        t_m = fix.TARGETS[0]
        m = os.path.join(tmp, "ext_gate.exe")
        open(m, "wb").write(bytearray(4096) + bytes.fromhex("807808007405") + bytearray(4096))
        a = fix.analyze_target(t_m, m)
        print(f"  ext manager gate: {a.status} {a.detail}")
        ok &= a.status == "unpatched" and len(a.plan) == 1 and a.plan[0][0].name == "ext 旧编码"
        written, err = fix.patch_target(t_m, m, log)
        a2 = fix.analyze_target(t_m, m)
        ok &= written and err is None and a2.status == "patched"
        t_v = next(x for x in fix.TARGETS if x.kind == "vscode")
        p_e = os.path.join(tmp, "extension_ext.js")
        open(p_e, "wb").write(b"xMARKER_A(y);z")
        a = fix.analyze_target(t_v, p_e)
        print(f"  ext js rule: {a.status} {a.detail}")
        ok &= a.status == "unpatched" and len(a.js_plan) == 1
        written, err = fix.patch_target(t_v, p_e, log)
        data = open(p_e, "rb").read()
        a2 = fix.analyze_target(t_v, p_e)
        ok &= written and err is None and a2.status == "patched" and b"MARKER_A_PATCHED" in data
        # 非法 JSON：整体忽略并重置为内置基线
        open(rp, "w", encoding="utf-8").write("{not json")
        n2, lines2 = fix.load_and_apply_rules_file(rp)
        print(f"  invalid json: n={n2} lines={len(lines2)}")
        ok &= n2 == 0 and len(lines2) == 1
        m2 = os.path.join(tmp, "ext_gate2.exe")
        open(m2, "wb").write(bytearray(4096) + bytes.fromhex("807808007405") + bytearray(4096))
        a3 = fix.analyze_target(t_m, m2)
        print(f"  after reset, fresh ext-sig file: {a3.status}")
        ok &= a3.status == "unknown"
        err_empty = fix.fetch_rules_update("")
        err_http = fix.fetch_rules_update("http://example.com/rules.json")
        print(f"  url guards: empty={err_empty!r} http={err_http!r}")
        ok &= bool(err_empty) and "https" in (err_http or "").lower()
        fix.apply_external_rules({})  # 清理：恢复内置规则基线

        # ---- 3-tier rollback & undo journal ----
        print("\n== undo journal & 3-tier rollback ==")
        udir = os.path.join(tmp, "undo")
        t_m = fix.TARGETS[0]
        sig_m = bytes.fromhex("807808007447488b94248800000048895060488b94249000000048895068")
        p_u = os.path.join(tmp, "ls_undo.exe")
        open(p_u, "wb").write(bytearray(4096) + sig_m + bytearray(4096))
        h0 = sha(p_u)
        w_ok, w_err = fix.patch_target(t_m, p_u, log, record_undo=True, undo_dir=udir)
        ok &= w_ok and w_err is None and fix.has_valid_undo(t_m, p_u, base_dir=udir)
        # 删除 .agybak，仅靠 Tier 2 Undo Journal 精确回滚
        os.remove(p_u + t_m.backup_ext)
        err_u = fix.restore_target(t_m, p_u, log, undo_dir=udir)
        ok &= err_u is None and sha(p_u) == h0 and fix.analyze_target(t_m, p_u).status == "unpatched"
        print(f"  binary tier-2 undo (no .agybak): err={err_u} sha_identical={sha(p_u) == h0}")

        # Tier 1 过期备份拦截（备份大小不匹配且无 Undo Journal）
        p_st = os.path.join(tmp, "ls_stale.exe")
        open(p_st, "wb").write(bytearray(4096) + bytes.fromhex("c64008019090") + sig_m[6:] + bytearray(4096))
        open(p_st + t_m.backup_ext, "wb").write(bytearray(1024) + sig_m)  # 旧版不同大小
        err_st = fix.restore_target(t_m, p_st, log, undo_dir=os.path.join(tmp, "empty_undo"))
        ok &= bool(err_st)
        print(f"  binary tier-1 stale backup blocked: {err_st!r}")

        # JS Tier 2 Undo Journal 回滚（删除 .agybak 后仍可比特级还原）
        t_v = next(x for x in fix.TARGETS if x.kind == "vscode")
        p_uj = os.path.join(tmp, "ext_undo.js")
        open(p_uj, "wb").write(
            b"async function ud(a){let ha=t!=null?t:Ac(),ta=(0,pa.dirname)(ha);return ha}"
        )
        hj0 = sha(p_uj)
        wj_ok, wj_err = fix.patch_target(t_v, p_uj, log, record_undo=True, undo_dir=udir)
        ok &= wj_ok and wj_err is None
        os.remove(p_uj + t_v.backup_ext)
        err_uj = fix.restore_target(t_v, p_uj, log, undo_dir=udir)
        ok &= err_uj is None and sha(p_uj) == hj0 and fix.analyze_target(t_v, p_uj).status == "unpatched"
        print(f"  js tier-2 undo (no .agybak): err={err_uj} sha_identical={sha(p_uj) == hj0}")

        # Tier 3：agy 可逆，manager 不可逆（拒绝盲改）
        ok_m3, why_m3 = fix.can_tier3_unpatch(t_m, p_st)
        ok &= not ok_m3 and why_m3 == "non_invertible"
        t_a = fix.TARGETS[1]
        p_a3 = os.path.join(tmp, "agy_t3.exe")
        open(p_a3, "wb").write(
            bytearray(64)
            + bytes.fromhex("4885c90f8401000000807908000f85020000004889c8")
            + bytearray(64)
        )
        ha0 = sha(p_a3)
        fix.patch_target(t_a, p_a3, log, record_undo=False)
        os.remove(p_a3 + t_a.backup_ext)
        ok_a3, _ = fix.can_tier3_unpatch(t_a, p_a3)
        err_a3 = fix.restore_target(t_a, p_a3, log, allow_tier3=True, undo_dir=os.path.join(tmp, "empty_undo"))
        ok &= ok_a3 and err_a3 is None and sha(p_a3) == ha0
        print(f"  tier-3: manager_blocked={not ok_m3} agy_reversed={sha(p_a3) == ha0}")

        # allow_dynamic=False 开关生效：篡改 1.6.1 副本时返回 unknown
        if tampered:
            p_nd = os.path.join(tmp, "agy_nodyn.exe")
            shutil.copy2(bak, p_nd)
            with open(p_nd, "r+b") as f:
                f.seek(0x4043C1E)
                f.write(bytes.fromhex("4889c1"))
            a_nd = fix.analyze_target(t_a, p_nd, allow_dynamic=False)
            ok &= a_nd.status == "unknown" and not a_nd.dynamic
            print(f"  allow_dynamic=False: status={a_nd.status} dynamic={a_nd.dynamic}")

        # 主题解析 + STRINGS 中英键完全一致
        ok &= fix.resolve_theme("light") == "light"
        ok &= fix.resolve_theme("dark") == "dark"
        ok &= fix.resolve_theme("system") in ("light", "dark")
        zh_k, en_k = set(fix.STRINGS["zh"]), set(fix.STRINGS["en"])
        ok &= zh_k == en_k
        print(f"  theme & strings parity: keys={len(zh_k)} diff={len(zh_k ^ en_k)}")

        # ---- i18n: zh / en labels & analysis messages ----
        print("\n== i18n ==")
        fix.set_language("en")
        ok &= fix.target_title(fix.TARGETS[0]) == "Antigravity Manager"
        ok &= fix.tr("btn_settings") == "Settings"
        ok &= "File not found" in fix.analyze_target(fix.TARGETS[0], os.path.join(tmp, "missing.exe")).reason
        empty_bin = os.path.join(tmp, "unknown.exe")
        open(empty_bin, "wb").write(b"not a known binary")
        ok &= "No known gate signature" in fix.analyze_target(fix.TARGETS[0], empty_bin).reason
        ok &= fix.disclaimer_text().startswith("AGY Fix Disclaimer")
        fix.set_language("zh")
        ok &= fix.target_title(fix.TARGETS[0]) == "Antigravity 主程序"
        ok &= fix.tr("btn_settings") == "设置"
        ok &= "未找到文件" in fix.analyze_target(fix.TARGETS[0], os.path.join(tmp, "missing.exe")).reason
        ok &= "未找到已知门禁签名" in fix.analyze_target(fix.TARGETS[0], empty_bin).reason
        ok &= fix.disclaimer_text().startswith("AGY Fix 免责声明")
        print("  zh/en target titles, buttons, analysis reasons and disclaimers OK")

        # ---- version compare & update metadata ----
        print("\n== update helper ==")
        ok &= fix.parse_version_tuple("v1.0.0") == (1, 0, 0)
        ok &= fix.parse_version_tuple("1.2.3-beta.1") == (1, 2, 3)
        ok &= fix.is_newer_version("1.0.1", "1.0.0") is True
        ok &= fix.is_newer_version("v1.1.0", "1.0.9") is True
        ok &= fix.is_newer_version("1.0.0", "1.0.0") is False
        ok &= fix.is_newer_version("0.9.9", "1.0.0") is False
        ok &= fix.REPO_URL == "https://github.com/Present429/AGY-Fix"
        ok &= fix.ISSUES_URL.startswith(fix.REPO_URL)
        ok &= fix.RELEASES_API_URL.startswith("https://api.github.com/")
        ok &= fix.open_url_safe("http://example.com") is False
        print("  version comparison & repo/url guards OK")

        # ---- network latency tiers & summary ----
        print("\n== network latency tiers ==")
        ok &= fix.classify_latency(120) == "excellent"
        ok &= fix.classify_latency(300) == "excellent"
        ok &= fix.classify_latency(301) == "good"
        ok &= fix.classify_latency(800) == "good"
        ok &= fix.classify_latency(1200) == "fair"
        ok &= fix.classify_latency(2400) == "poor"
        ok &= fix.classify_latency(3500) == "severe"
        ok &= fix.classify_latency(None) == "fail"
        s_sev = fix.summarize_network_results([
            {"ok": True, "ms": 200},
            {"ok": True, "ms": 4200},
        ])
        ok &= s_sev["overall"] == "severe" and s_sev["max_ms"] == 4200 and s_sev["avg_ms"] == 2200
        s_part = fix.summarize_network_results([
            {"ok": True, "ms": 400},
            {"ok": False, "ms": None},
        ])
        ok &= s_part["overall"] == "partial" and s_part["bad"] == 1 and s_part["avg_ms"] == 400
        s_all = fix.summarize_network_results([{"ok": False, "ms": None}])
        ok &= s_all["overall"] == "all_bad" and s_all["avg_ms"] is None
        print("  latency classification & summary OK")

        print("\n" + ("PASS" if ok else "FAIL"))
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
