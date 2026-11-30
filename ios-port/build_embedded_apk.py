#!/usr/bin/env python3
"""Build an Android input for the iOS compatibility layer from the fixed v125 APK.

The output is an unsigned intermediate. It must be embedded in an iOS host and
is not a playable IPA by itself.
"""
from pathlib import Path
import argparse
import hashlib
import os
import shutil
import struct
import subprocess
import tempfile
import zipfile

from prepare_legacy_core import prepare
from patch_offline_entry import patch as patch_offline_entry

BASELINE_SHA256 = '6c03fa14f8152d0e14d019ce98c11a0663d4127e82b080f7180541aa80c23c7b'


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def dex_classes(data: bytes) -> set[str]:
    if not data.startswith(b'dex\n') or len(data) < 112:
        raise ValueError('Invalid DEX header')
    def word(offset: int) -> int:
        return struct.unpack_from('<I', data, offset)[0]
    string_count, string_offset = word(0x38), word(0x3c)
    type_count, type_offset = word(0x40), word(0x44)
    class_count, class_offset = word(0x60), word(0x64)
    def string(index: int) -> str:
        if index >= string_count:
            raise ValueError('Invalid DEX string index')
        offset = word(string_offset + 4 * index)
        while data[offset] & 0x80:
            offset += 1
        offset += 1
        return data[offset:data.index(b'\0', offset)].decode('utf-8')
    result = set()
    for index in range(class_count):
        class_index = word(class_offset + 32 * index)
        if class_index >= type_count:
            raise ValueError('Invalid DEX type index')
        result.add(string(word(type_offset + 4 * class_index)))
    return result


def build(apk: Path, output: Path, jdk: Path, android_jar: Path, r8: Path) -> None:
    apk, output = apk.resolve(), output.resolve()
    if apk == output:
        raise ValueError('Input and output APK must be different')
    if sha256(apk) != BASELINE_SHA256:
        raise ValueError('Input APK does not match the fixed v125 SHA-256')
    if output.exists():
        raise FileExistsError(output)
    if not android_jar.is_file() or not r8.is_file():
        raise FileNotFoundError('Android platform jar or R8 jar missing')
    java, javac, jar = (jdk / 'bin' / name for name in ('java', 'javac', 'jar'))
    if not all(path.is_file() for path in (java, javac, jar)):
        raise FileNotFoundError('JDK tools missing')
    if not shutil.which('zip'):
        raise FileNotFoundError('zip tool missing')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='witch-ios-', dir=output.parent) as temp:
        work = Path(temp)
        generated = work / 'generated'
        prepare(generated)
        sources = sorted((generated / 'src').rglob('*.java'))
        source_list = work / 'sources.txt'
        source_list.write_text(''.join('"' + str(path).replace('\\', '\\\\').replace('"', '\\"') + '"\n'
                                       for path in sources), encoding='utf-8')
        classes = work / 'classes'
        classes.mkdir()
        subprocess.run([str(javac), '--release', '8', '-encoding', 'UTF-8', '-classpath',
                        str(android_jar), '-d', str(classes), '@' + str(source_list)], check=True)
        archive = work / 'core.jar'
        subprocess.run([str(jar), 'cf', str(archive), '-C', str(classes), '.'], check=True)
        dex_dir = work / 'dex'
        dex_dir.mkdir()
        subprocess.run([str(java), '-cp', str(r8), 'com.android.tools.r8.D8', '--min-api', '26',
                        '--output', str(dex_dir), str(archive)], check=True)
        dex = dex_dir / 'classes.dex'
        if not dex.is_file() or (dex_dir / 'classes2.dex').exists():
            raise ValueError('Expected one DEX file for the client bridge and gameplay core')
        generated_dex = dex.read_bytes()
        new_classes = dex_classes(generated_dex)
        with zipfile.ZipFile(apk) as original:
            primary_dex = original.read('classes.dex')
            previous_classes = dex_classes(original.read('classes2.dex'))
        missing = previous_classes - new_classes
        if any('$$ExternalSyntheticBackport' not in name for name in missing):
            raise ValueError('Generated DEX is missing original classes: ' + ', '.join(sorted(missing)))
        if any(name.encode('utf-8') in primary_dex for name in missing):
            raise ValueError('Primary DEX references a missing synthetic class')
        collisions = dex_classes(primary_dex) & new_classes
        if collisions:
            raise ValueError('Generated DEX duplicates primary classes: ' + ', '.join(sorted(collisions)))
        stage = work / 'stage'
        stage.mkdir()
        with zipfile.ZipFile(apk) as original:
            for member, data in patch_offline_entry(original).items():
                target = stage / member
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        shutil.copyfile(dex, stage / 'classes2.dex')
        shutil.copytree(generated / 'assets', stage / 'assets', dirs_exist_ok=True)
        for resource in (generated / 'resources').glob('*.json'):
            shutil.copyfile(resource, stage / resource.name)
        temporary_apk = work / 'intermediate.apk'
        shutil.copyfile(apk, temporary_apk)
        remove = subprocess.run(['zip', '-qd', str(temporary_apk), 'META-INF/*.SF', 'META-INF/*.RSA',
                                 'META-INF/*.DSA', 'META-INF/*.EC', 'META-INF/MANIFEST.MF'])
        if remove.returncode not in (0, 12):
            raise subprocess.CalledProcessError(remove.returncode, remove.args)
        members = [str(path.relative_to(stage)) for path in stage.rglob('*') if path.is_file()]
        subprocess.run(['zip', '-q', str(temporary_apk), *members], cwd=stage, check=True)
        with zipfile.ZipFile(temporary_apk) as result:
            names = result.namelist()
            if len(names) != len(set(names)) or 'classes2.dex' not in names:
                raise ValueError('Output APK has duplicate entries or lacks its generated DEX')
            for member in members:
                if member not in names:
                    raise ValueError('Output APK is missing ' + member)
        os.replace(temporary_apk, output)
    print('Intermediate APK:', output)
    print('SHA-256:', sha256(output))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apk', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--jdk', type=Path, required=True)
    parser.add_argument('--android-jar', type=Path, required=True)
    parser.add_argument('--r8', type=Path, required=True)
    args = parser.parse_args()
    build(args.apk, args.output, args.jdk, args.android_jar, args.r8)


if __name__ == '__main__':
    main()
