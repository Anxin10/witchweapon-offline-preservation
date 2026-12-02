#!/usr/bin/python3
"""Launch the local Mac game while holding its save synchronization lock."""
import fcntl
import os
from pathlib import Path
import subprocess
import sys

resources=Path(__file__).resolve().parent.parent/'Resources'
root=Path.home()/'Library/Application Support/WitchWeaponMac'
root.mkdir(parents=True,exist_ok=True)
with open(root/'session.lock','a+') as lock:
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: raise SystemExit('遊戲或同步工具已在執行。')
    sys.path.insert(0,str(resources))
    from sync import recover_local
    data=root/'data'; data.mkdir(exist_ok=True)
    recover_local(data)
    runtime=resources/'java-runtime'; angle=resources/'angle'
    env=os.environ.copy()
    for key in ('TL_AOT_DIR','TL_CTL','TL_NO_READBACK','TL_TOUCH_LOG','TL_AUDIO_MUTE'):
        env.pop(key,None)
    env.update(TL_ART=str(runtime/'com.android.art'),TL_FRAMEWORK=str(runtime/'husk-framework.dex'),TL_FRAMEWORK_RES=str(runtime/'framework-res.apk'),TL_TMP=str(root),TL_DATA=str(data),TL_PACKAGE='com.codex.witchweapon.online.originalui.test',TL_ANGLE_EGL=str(angle/'libEGL.dylib'),TL_ANGLE_GLES=str(angle/'libGLESv2.dylib'),TL_OFFLINE_ONLY='1',TL_DIRECT_SURFACE='1')
    with open(root/'game.log','w') as log:
        result=subprocess.run([str(resources.parent/'MacOS/witch-mac'),str(resources/'game.apk'),'2147483647','1748','804'],env=env,stdout=log,stderr=subprocess.STDOUT)
    raise SystemExit(result.returncode)
