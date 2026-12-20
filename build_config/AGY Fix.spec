# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['../src/AGYFix.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('../assets/agyfix.ico', '.'),
        ('../assets/agyfix_512.png', '.'),
        ('../assets/agyfix_256.png', '.'),
        ('../assets/agyfix_40.png', '.'),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['numpy', 'unittest', 'pydoc', 'doctest', 'sqlite3', 'xmlrpc'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AGY Fix',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['../assets/agyfix.ico'],
    version='version_info.txt',
)
