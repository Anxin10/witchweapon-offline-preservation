"""Restore the existing local-mode visitor button in the reviewed v125 assets."""
import hashlib
import re
import zipfile
import UnityPy

PREFAB = 'assets/assetbundle/assets/resources/ui/prefab/login/loginmain.ab'
SCENE = 'assets/assetbundle/scene/loginfromal.ab'
INDEX = 'assets/m.assets_list.txt'
ENTRIES = ((PREFAB, None, 1014635688734296921, -5276754001437707263),
           (SCENE, 'BuildPlayer-LoginFromal', 413, 4442))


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
    lines = apk.read(INDEX).decode('utf-8').splitlines()
    for member, data in changed.items():
        name = '/' + member.removeprefix('assets/assetbundle/')
        hits = [i for i, line in enumerate(lines) if '=' + name + ':' in line]
        if len(hits) != 1 or not re.fullmatch(r'[0-9a-f]{32}=' + re.escape(name) + r':[0-9]+', lines[hits[0]]):
            raise ValueError('Unexpected asset index row for ' + name)
        lines[hits[0]] = hashlib.md5(data).hexdigest() + '=' + name + ':' + str(len(data))
    changed[INDEX] = ('\n'.join(lines) + '\n').encode('utf-8')
    return changed
