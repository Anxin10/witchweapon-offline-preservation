#!/usr/bin/python3
"""Manual transfer of closed-game saves, with local backups and readback verification."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from datetime import datetime

CORE='files/embedded-gameplay/data/users/local_single_player_01/offline_save_v1.json'
PROFILE='files/offline_save_v1.json'
PREFS='shared_prefs/com.codex.witchweapon.online.originalui.test.v2.playerprefs.xml'
PARTS=('files/embedded-gameplay/data',PROFILE,PREFS)
ROOT=Path.home()/'Library/Application Support/WitchWeaponMac'
DEFAULT={}

def files(root):
    return sorted(p for part in PARTS for p in ([root/part] if (root/part).is_file() else (root/part).rglob('*')) if p.is_file() or p.is_symlink())

def validate(root):
    for rel in (CORE,PROFILE,PREFS):
        if not (root/rel).is_file(): raise ValueError('存檔不完整：'+rel)
    for p in files(root):
        if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()): raise ValueError('存檔包含不允許的連結')
        if p.stat().st_size>16*1024*1024: raise ValueError('存檔超過大小限制')
        if p.name.endswith(('.bak','.new')): raise ValueError('遊戲存檔尚未完成寫入，請正常退出遊戲後重試')
    try:
        core=json.loads((root/CORE).read_text()); profile=json.loads((root/PROFILE).read_text())
    except (ValueError,UnicodeError) as e: raise ValueError('存檔 JSON 損壞') from e
    if not isinstance(core,dict) or core.get('version')!=1 or not isinstance(profile,dict) or profile.get('version')!=1:
        raise ValueError('不支援的存檔格式')
    if not core.get('roleCreated') or not isinstance(core.get('legacyRoleId'),int): raise ValueError('角色資料不完整')
    if len(files(root))>1024: raise ValueError('存檔檔案數量異常')
    return core

def digest(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files(root)}

def copy_parts(source,dest):
    for part in PARTS:
        src=source/part; dst=dest/part; dst.parent.mkdir(parents=True,exist_ok=True)
        if src.is_dir(): shutil.copytree(src,dst,dirs_exist_ok=True)
        else: shutil.copy2(src,dst)

def recover_local(dest):
    journal=dest.parent/'pending-sync.json'
    if not journal.exists(): return
    record=json.loads(journal.read_text())
    if record['dest']!=str(dest): raise RuntimeError('未完成的同步屬於另一個資料目錄')
    backup=Path(record['backup'])
    if record['existed']: validate(backup)
    for part in PARTS:
        target=dest/part
        if target.is_dir(): shutil.rmtree(target)
        elif target.exists(): target.unlink()
        if record['existed']:
            target.parent.mkdir(parents=True,exist_ok=True)
            if (backup/part).is_dir(): shutil.copytree(backup/part,target)
            else: shutil.copy2(backup/part,target)
    if record['existed']: validate(dest)
    journal.unlink()

def install_local(source,dest,backup):
    recover_local(dest)
    validate(source)
    exists=any((dest/part).exists() for part in PARTS)
    if exists:
        validate(dest); copy_parts(dest,backup)
    journal=dest.parent/'pending-sync.json'
    temporary=dest.parent/'pending-sync.tmp'
    with open(temporary,'w') as f:
        json.dump(dict(dest=str(dest),backup=str(backup),existed=exists),f)
        f.flush(); os.fsync(f.fileno())
    os.replace(temporary,journal)
    staged=Path(tempfile.mkdtemp(prefix='save-stage-',dir=dest.parent))
    try:
        copy_parts(source,staged); validate(staged)
        for part in PARTS:
            target=dest/part
            target.parent.mkdir(parents=True,exist_ok=True)
            old=staged/('old-'+str(PARTS.index(part)))
            if target.exists(): os.replace(target,old)
            os.replace(staged/part,target)
        if digest(dest)!=digest(source): raise ValueError('寫入後校驗失敗')
        journal.unlink()
    except Exception:
        # Restore each original part, including parts not yet reached by the loop.
        for index,part in enumerate(PARTS):
            target=dest/part; old=staged/('old-'+str(index))
            if old.exists():
                if target.is_dir(): shutil.rmtree(target)
                elif target.exists(): target.unlink()
                os.replace(old,target)
        recover_local(dest)
        raise
    finally: shutil.rmtree(staged,ignore_errors=True)

def command(config,*args,json_result=False):
    with tempfile.TemporaryDirectory() as t:
        output=Path(t)/'result.json'
        argv=['/usr/bin/xcrun','devicectl','device',*args,'--device',config['device'],'-t','30']
        if json_result: argv += ['--json-output',str(output)]
        p=subprocess.run(argv,capture_output=True,text=True)
        if p.returncode: raise RuntimeError((p.stderr or p.stdout).strip())
        return json.loads(output.read_text())['result'] if json_result else p.stdout

def busy(config):
    result=command(config,'info','processes',json_result=True)
    return any('/LiveContainer' in p.get('executable','') or '/Husk' in p.get('executable','') for p in result.get('runningProcesses',[]))

def base(config):
    return 'Documents/Data/Application/'+config['guest']+'/Library/Application Support/WitchWeapon'

def download(config,dest):
    for part in PARTS:
        target=dest/part; target.parent.mkdir(parents=True,exist_ok=True)
        command(config,'copy','from','--domain-type','appDataContainer','--domain-identifier',config['container'],'--source',base(config)+'/'+part,'--destination',str(target))
    validate(dest)

def require_same_files(left,right):
    if set(digest(left))!=set(digest(right)):
        raise ValueError('兩邊的存檔檔案集合不同；已停止覆蓋，請保留備份供檢查。')

def phone_journal(root,backup,config=None):
    temporary=root/'pending-phone-sync.tmp'
    with open(temporary,'w') as f:
        json.dump(dict(backup=str(backup),config=config),f); f.flush(); os.fsync(f.fileno())
    os.replace(temporary,root/'pending-phone-sync.json')

def recover_phone(config,root):
    journal=root/'pending-phone-sync.json'
    if not journal.exists(): return
    record=json.loads(journal.read_text())
    if record.get('config') is not None and record['config']!=config:
        raise RuntimeError('尚有另一支裝置的未完成同步；請勿改動裝置設定。')
    if busy(config): raise RuntimeError('上次手機同步尚未完成，請先完全關閉 LiveContainer，讓工具還原備份。')
    backup=Path(record['backup']); validate(backup)
    with tempfile.TemporaryDirectory(dir=root) as t:
        stage=Path(t)
        # Interrupted destination JSON may be missing or truncated. Restore from
        # the validated journal backup before validating destination contents.
        upload(config,backup)
        check=stage/'restored'; download(config,check)
        if digest(check)!=digest(backup): raise RuntimeError('手機還原後校驗失敗，已保留復原記錄與備份：'+str(backup))
    journal.unlink()

def transfer(action,root=ROOT,allow_live_snapshot=False):
    root.mkdir(parents=True,exist_ok=True)
    config=dict(DEFAULT)
    if (root/'device.json').exists(): config.update(json.loads((root/'device.json').read_text()))
    if any(not config.get(k) for k in ('device','container','guest')): raise RuntimeError('尚未設定 iPhone 裝置，請重新安裝同步設定。')
    stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup=root/'backups'/stamp; backup.mkdir(parents=True)
    with open(root/'session.lock','a+') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError('請先結束 Mac 上的魔女兵器，再同步存檔。')
        recover_local(root/'data')
        recover_phone(config,root)
        phone_busy=busy(config)
        if phone_busy and not (action=='pull' and allow_live_snapshot):
            raise RuntimeError('請先在 iPhone 完全關閉 LiveContainer（從多工畫面向上滑掉），再按同步。')
        with tempfile.TemporaryDirectory(dir=root) as t:
            stage=Path(t); phone=stage/'phone'; download(config,phone)
            copy_parts(phone,backup/'iphone')
            if action=='pull':
                if phone_busy:
                    # Initial read-only seed: accept only two identical consecutive snapshots.
                    again=stage/'again'; download(config,again)
                    if digest(phone)!=digest(again): raise RuntimeError('iPhone 進度正在變動，請結束遊戲後同步。')
                install_local(phone,root/'data',backup/'mac')
            else:
                validate(root/'data'); copy_parts(root/'data',backup/'mac')
                require_same_files(phone,root/'data')
                phone_journal(root,backup/'iphone',config)
                try:
                    upload(config,root/'data')
                    check=stage/'check'; download(config,check)
                    if digest(check)!=digest(root/'data'): raise RuntimeError('手機寫入後校驗不符')
                    (root/'pending-phone-sync.json').unlink()
                except Exception as error:
                    try: recover_phone(config,root)
                    except Exception as rollback: raise RuntimeError('同步未完成，原存檔備份與復原記錄已保留；請保持手機遊戲關閉並重開同步工具。備份：'+str(backup)+'\n'+str(rollback)) from rollback
                    raise RuntimeError('同步失敗，已還原並校驗手機原本存檔：'+str(error)) from error
        (root/'last-sync.json').write_text(json.dumps(dict(action=action,at=stamp,backup=str(backup)),ensure_ascii=False))
        return '同步完成。下次請只在其中一台遊玩，切換裝置前先同步。\n備份：'+str(backup)

def upload(config,source):
    for p in files(source):
        if busy(config): raise RuntimeError('iPhone 遊戲正在執行，停止寫入。')
        # copy-to skips unmodified files; fresh timestamps ensure the selected snapshot is transferred.
        os.utime(p,None)
        command(config,'copy','to','--domain-type','appDataContainer','--domain-identifier',config['container'],'--source',str(p),'--destination',base(config)+'/'+p.relative_to(source).as_posix())

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['pull','push']); parser.add_argument('--initial-snapshot',action='store_true'); args=parser.parse_args()
    try: print(transfer(args.action,allow_live_snapshot=args.initial_snapshot))
    except Exception as e: print(str(e)); raise SystemExit(1)
