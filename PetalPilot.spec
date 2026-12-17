# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_dynamic_libs
from PyInstaller.utils.hooks import collect_all

datas = [('app/bloom.png', '.'), ('work/asr/short.onnx', 'asr'), ('work/asr/decoder_model_merged_quantized.onnx', 'asr'), ('work/asr/tokenizer.json', 'asr'), ('work/asr/generation_config.json', 'asr')]
binaries = []
hiddenimports = ['_sounddevice_data']
binaries += collect_dynamic_libs('onnxruntime')
tmp_ret = collect_all('_sounddevice_data')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['app/mac.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['onnx', 'huggingface_hub'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PetalPilot',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['docs/icon.png'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='PetalPilot',
)
app = BUNDLE(

    coll,
    name='PetalPilot.app',
    icon='docs/icon.png',
    bundle_identifier='com.govindusasanka.petalpilot',
    info_plist={'LSUIElement': True, 'NSMicrophoneUsageDescription':'PetalPilot transcribes your spoken commands locally when you click the flower.'},
)
