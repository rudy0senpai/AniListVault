# -*- mode: python ; coding: utf-8 -*-
import os


a = Analysis(
    ['src/animevault/cli.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('src/animevault/resources/locales', 'animevault/resources/locales'),
        ('src/animevault/resources/media', 'src/animevault/resources/media'),
        ('src/animevault/ui/web/dist', 'animevault/ui/web/dist'),
        ('src/animevault/ui/recommendations_web/dist', 'animevault/ui/recommendations_web/dist'),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AnimeVault',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=os.environ.get('ANIMEVAULT_CODESIGN_IDENTITY') or None,
    entitlements_file=None,
    icon=['src/animevault/resources/media/app.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AnimeVault',
)
