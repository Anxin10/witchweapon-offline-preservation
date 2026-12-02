"""Restore the existing local-mode visitor button in the reviewed v125 assets."""
import hashlib
import re
import zipfile
import UnityPy

PREFAB = 'assets/assetbundle/assets/resources/ui/prefab/login/loginmain.ab'
SCENE = 'assets/assetbundle/scene/loginfromal.ab'
LUA_BUNDLE = 'assets/assetbundle/lua/lua.ab'
INDEX = 'assets/m.assets_list.txt'
ENTRIES = ((PREFAB, None, 1014635688734296921, -5276754001437707263),
           (SCENE, 'BuildPlayer-LoginFromal', 413, 4442))
AUTOLOGIN_TRIGGER = 'VideoManager.ClosePVToLoginFormal()'
AUTOLOGIN_BEGIN = '-- BEGIN CODEX OFFLINE AUTOLOGIN'
AUTOLOGIN_LUA = """-- BEGIN CODEX OFFLINE AUTOLOGIN
do
    local ok, err = pcall(function()
        require 'tolua.reflection'
        tolua.loadassembly('Assembly-CSharp')
        local kind = typeof('WaterBell.ProjX.Data.Local.UserAccCacheMngr')
        local flags = 65535
        local manager = tolua.gettypemethod(kind, 'GetInstance', flags):Call()
        local stringType = typeof('System.String')
        local setLast = tolua.gettypemethod(kind, 'SetLastLoginAccCache', flags,
            System.Type.DefaultBinder,
            {stringType, stringType, stringType, stringType}, nil)
        setLast:Call(manager, 'offline-local', 'offline-local', '3', '')
        tolua.gettypemethod(kind, 'AddLastLoginAccCache', flags):Call(manager)
        UnityEngine.Debug.Log('WWR_OFFLINE_AUTOLOGIN_SEEDED')
    end)
    if not ok then UnityEngine.Debug.LogError('WWR_OFFLINE_AUTOLOGIN_ERR ' .. tostring(err)) end
end
-- END CODEX OFFLINE AUTOLOGIN
"""


def _patch_lua_autologin(raw: bytes) -> bytes:
    bundle = UnityPy.load(raw)
    changed = 0
    for obj in bundle.objects:
        if obj.type.name != 'TextAsset':
            continue
        tree = obj.read_typetree()
        if tree.get('m_Name') != 'init.lua':
            continue
        changed += 1
        script = tree['m_Script']
        text = script.decode('utf-8') if isinstance(script, bytes) else script
        if text.count(AUTOLOGIN_TRIGGER) != 1 or AUTOLOGIN_BEGIN in text:
            raise ValueError('Unexpected init.lua autologin trigger state')
        patched = text.replace(AUTOLOGIN_TRIGGER, AUTOLOGIN_LUA + AUTOLOGIN_TRIGGER, 1)
        tree['m_Script'] = patched.encode('utf-8') if isinstance(script, bytes) else patched
        obj.save_typetree(tree)
    if changed != 1:
        raise ValueError('Expected exactly one init.lua TextAsset')
    data = bundle.file.save(packer='original')
    again = UnityPy.load(data)
    verified = False
    for obj in again.objects:
        if obj.type.name == 'TextAsset':
            tree = obj.read_typetree()
            if tree.get('m_Name') == 'init.lua':
                s = tree['m_Script']
                t = s.decode('utf-8') if isinstance(s, bytes) else s
                verified = AUTOLOGIN_BEGIN in t
    if not verified:
        raise ValueError('Autologin patch did not survive lua.ab serialization')
    return data


def patch(apk: zipfile.ZipFile) -> dict[str, bytes]:
    changed = {}
    for member, filename, button_id, label_id in ENTRIES:
        bundle = UnityPy.load(apk.read(member))
        objects = ({obj.path_id: obj for obj in bundle.objects} if filename is None
                   else bundle.file.files[filename].objects)
        button = objects[button_id].read_typetree()
        label = objects[label_id].read_typetree()
        if button.get('m_Name') != 'RegistBtn' or button.get('m_IsActive') is not False or label.get('mText') != '本地模式':
            raise ValueError('Unexpected offline entry in ' + member)
        before = {key: hashlib.sha256(obj.get_raw_data()).digest() for key, obj in objects.items()}
        button['m_IsActive'] = True
        objects[button_id].save_typetree(button)
        data = bundle.file.save(packer='original')
        again = UnityPy.load(data)
        after = ({obj.path_id: obj for obj in again.objects} if filename is None
                 else again.file.files[filename].objects)
        if set(before) != set(after) or {key for key, obj in after.items()
                if hashlib.sha256(obj.get_raw_data()).digest() != before[key]} != {button_id}:
            raise ValueError('Unexpected login bundle changes in ' + member)
        if after[button_id].read_typetree().get('m_IsActive') is not True:
            raise ValueError('Offline entry did not survive serialization')
        changed[member] = data
    changed[LUA_BUNDLE] = _patch_lua_autologin(apk.read(LUA_BUNDLE))
    lines = apk.read(INDEX).decode('utf-8').splitlines()
    for member, data in changed.items():
        name = '/' + member.removeprefix('assets/assetbundle/')
        hits = [i for i, line in enumerate(lines) if '=' + name + ':' in line]
        if len(hits) != 1 or not re.fullmatch(r'[0-9a-f]{32}=' + re.escape(name) + r':[0-9]+', lines[hits[0]]):
            raise ValueError('Unexpected asset index row for ' + name)
        lines[hits[0]] = hashlib.md5(data).hexdigest() + '=' + name + ':' + str(len(data))
    changed[INDEX] = ('\n'.join(lines) + '\n').encode('utf-8')
    return changed
