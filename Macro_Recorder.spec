# -*- mode: python ; coding: utf-8 -*-
"""
Highly Optimized PyInstaller Spec File for Macro Recorder (Single Directory Mode)
- Excludes unused massive PySide6 modules to shrink file size.
- Filters out unused large native DLLs (ffmpeg, opengl32sw, Qt6Qml, Qt6Quick, etc.) directly.
- Uses Single Directory (onedir) mode for 0ms startup delay.
- Disables UPX to eliminate decompression overhead at startup.
- Optimises Python bytecode compilation (optimize=2).
"""

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Heavy data/science libraries
        'torch', 'matplotlib', 'scipy', 'pandas', 'sympy', 'jupyter', 'IPython', 
        # Large unused standard libraries
        'tkinter', 'sqlite3', 'test', 'distutils', 'unittest',
        # Unused PIL plugins
        'PIL.SpiderImagePlugin',
        # Unused massive PySide6 subpackages
        'PySide6.QtNetwork', 
        'PySide6.QtQml', 
        'PySide6.QtWebEngineCore', 
        'PySide6.QtWebEngineWidgets', 
        'PySide6.QtQuick', 
        'PySide6.QtSql', 
        'PySide6.QtXml', 
        'PySide6.QtSvg', 
        'PySide6.QtMultimedia', 
        'PySide6.QtOpenGL', 
        'PySide6.QtOpenGLWidgets',
        'PySide6.QtPositioning', 
        'PySide6.QtTest',
        'PySide6.QtCharts', 
        'PySide6.QtSensors', 
        'PySide6.QtSpatialAudio',
        'PySide6.QtPdf',
        'PySide6.QtPdfWidgets',
        'PySide6.QtBluetooth',
        'PySide6.QtNfc',
        'PySide6.QtWebChannel',
        'PySide6.QtWebSockets',
        'PySide6.Qt3DCore',
        'PySide6.Qt3DRender',
        'PySide6.Qt3DInput',
        'PySide6.Qt3DLogic',
        'PySide6.Qt3DExtras'
    ],
    noarchive=False,
    optimize=2,
)

# Custom Binary Filter: Strips out large unused native DLLs to save ~70MB+ space
excluded_dlls = {
    'qt6quick.dll', 
    'qt6qml.dll', 
    'qt6pdf.dll', 
    'opengl32sw.dll', 
    'qt6network.dll', 
    'qt6virtualkeyboard.dll', 
    'opencv_videoio_ffmpeg', 
    'qt6xml.dll',
    'qt6positioning.dll', 
    'qt6sensors.dll', 
    'qt6multimedia.dll', 
    'qt6spatialaudio.dll',
    'qt6qmlmodels.dll',
    'qt6quicktemplates2.dll',
    'qt6quickcontrols2.dll'
}

a.binaries = [x for x in a.binaries if not any(dll in x[0].lower() for dll in excluded_dlls)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Macro_Recorder',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False, # Disable UPX for maximum startup speed
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['icon.ico'],
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False, # Disable UPX for directories
    upx_exclude=[],
    name='Macro_Recorder',
)
