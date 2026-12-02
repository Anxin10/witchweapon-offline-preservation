#!/usr/bin/env python3
"""Build and install the Mac game from an existing Husk checkout and bundled APK."""
import argparse
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
from patch_runtime import prepare_dvm

HERE=Path(__file__).resolve().parent

def run(*args): subprocess.run([str(a) for a in args],check=True)
def clone(source,dest):
    if dest.exists(): return
    dest.parent.mkdir(parents=True,exist_ok=True)
    run('/bin/cp','-cR',source,dest)
def info(app,identifier,executable,title):
    contents=app/'Contents'; (contents/'MacOS').mkdir(parents=True,exist_ok=True); (contents/'Resources').mkdir(exist_ok=True)
    (contents/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier=identifier,CFBundleExecutable=executable,CFBundleName=title,CFBundleDisplayName=title,CFBundlePackageType='APPL',CFBundleVersion='1',CFBundleShortVersionString='0.1',NSHighResolutionCapable=True,LSMinimumSystemVersion='14.0',LSMultipleInstancesProhibited=True)))
    return contents

def main():
    p=argparse.ArgumentParser(); p.add_argument('--husk',type=Path,required=True); p.add_argument('--apk',type=Path,required=True); p.add_argument('--device'); p.add_argument('--container'); p.add_argument('--guest'); args=p.parse_args()
    config={k:getattr(args,k) for k in ('device','container','guest')}
    if any(config.values()):
        if not all(config.values()): p.error('--device, --container and --guest must be supplied together')
        root=Path.home()/'Library/Application Support/WitchWeaponMac'; root.mkdir(parents=True,exist_ok=True)
        (root/'device.json').write_text(json.dumps(config))
    husk=args.husk.resolve(); apps=Path.home()/'Applications'; apps.mkdir(exist_ok=True)
    app=apps/'魔女兵器 Mac.app'; contents=info(app,'com.codex.witchweapon.mac','launch.py','魔女兵器 Mac')
    native=husk/'src/translation-layer-next'; legacy=husk/'src/translation-layer'
    patched=husk/'build/witch-mac-runtime/husk-tl-dvm.c'; prepare_dvm(native/'husk-tl-dvm.c',patched)
    sources=[HERE/'host.m',patched]+[s for s in sorted(native.iterdir()) if s.suffix in ('.c','.m') and s.name not in ('husk-tl-unity-app.c','husk-tl-dvm.c')]+[legacy/n for n in ('husk-tl-elf.c','husk-tl-zip.c','husk-tl-sound.c')]
    frameworks=('AudioToolbox','Foundation','CoreFoundation','CoreText','CoreGraphics','Security','QuartzCore','Metal','IOSurface','ImageIO','WebKit','AppKit','VideoToolbox','CoreMedia','CoreVideo','Accelerate')
    cmd=['clang','-g','-O1','-fobjc-arc','-Wall','-Wno-unused-function','-Wno-deprecated-declarations','-I'+str(native),'-I'+str(legacy),'-DHUSK_JAVAAPP_SOURCE="'+str(husk/'tools/javaapp-test.c')+'"',*map(str,sources),'-Wl,-U,_husk_native_loaded_apk','-lz','-lm','-lresolv','-lsqlite3']
    for f in frameworks: cmd.extend(['-framework',f])
    run(*cmd,'-o',contents/'MacOS/witch-mac')
    shutil.copy2(HERE/'launch.py',contents/'MacOS/launch.py'); (contents/'MacOS/launch.py').chmod(0o755)
    resources=contents/'Resources'; shutil.copy2(HERE/'sync.py',resources/'sync.py'); clone(husk/'build/java-runtime',resources/'java-runtime'); clone(args.apk,resources/'game.apk')
    angle=Path('/Applications/Visual Studio Code.app/Contents/Frameworks/Electron Framework.framework/Versions/A/Libraries')
    for name in ('libEGL.dylib','libGLESv2.dylib'): clone(angle/name,resources/'angle'/name)
    sync=apps/'魔女兵器存檔同步.app'; sc=info(sync,'com.codex.witchweapon.sync','sync-ui','魔女兵器存檔同步')
    run('clang','-fobjc-arc',HERE/'sync-ui.m','-framework','AppKit','-o',sc/'MacOS/sync-ui')
    shutil.copy2(HERE/'sync.py',sc/'Resources/sync.py')
    for bundle in (app,sync): run('codesign','--force','--deep','--sign','-',bundle)
    for bundle in (app,sync):
        link=Path.home()/'Desktop'/bundle.name
        if not link.exists(): link.symlink_to(bundle)
    print('Installed:',app,sync,sep='\n')

if __name__=='__main__': main()
