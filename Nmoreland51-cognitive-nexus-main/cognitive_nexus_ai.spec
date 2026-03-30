# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

# Keep the package focused on runtime code only.
runtime_datas = [
    ('cognitive_nexus_ai.py', '.'),
    ('cognitive_nexus', 'cognitive_nexus'),
    ('requirements.txt', '.'),
    ('version.py', '.'),
]

# The app imports most core modules directly, so we keep hidden imports narrow.
# Optional heavy features are imported lazily; we only include the top-level
# packages PyInstaller commonly misses for those dynamic imports.
optional_hiddenimports = []
for module_name in (
    'torch',
    'diffusers',
    'PIL',
    'transformers',
    'accelerate',
    'safetensors',
):
    optional_hiddenimports.append(module_name)

a = Analysis(
    ['run.py'],
    pathex=[],
    binaries=[],
    datas=runtime_datas,
    hiddenimports=optional_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib',
        'numpy.random._examples',
        'pandas',
        'scipy',
        'sklearn',
        'pytest',
        'unittest',
        'IPython',
        'ipykernel',
        'jupyter_client',
        'jupyter_core',
        'notebook',
        'torchvision',
        'torchaudio',
        'tensorflow',
        'onnx',
        'onnxruntime',
        'opencv_python',
        'cv2',
        'seaborn',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='CognitiveNexusAI',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico'
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='CognitiveNexusAI'
)
