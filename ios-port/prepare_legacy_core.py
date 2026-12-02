#!/usr/bin/env python3
"""Prepare the preserved gameplay core for an Android transport.

The generated sources retain the upstream request handler and game logic. The
JDK-only HTTP listener is replaced by an exchange interface implemented by the
embedding app. Inputs are never edited.
"""
from pathlib import Path
import argparse
import json
import shutil
from patch_embedded_client import prepare_application, prepare_bridge

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'online' / 'legacy-server'
TRANSPORT = ROOT / 'ios-port' / 'src'
MATERIAL_TYPES = {'魔女材料': 1, '兵器材料': 2, '激发核心': 4}


def replace_once(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise ValueError('Unexpected upstream server source: ' + before)
    return text.replace(before, after, 1)


def prepare(output: Path) -> None:
    if output.exists() and any(output.iterdir()):
        raise FileExistsError('Output directory must be empty: ' + str(output))
    sources = output / 'src'
    resources = output / 'resources'
    shutil.copytree(SOURCE / 'src', sources, dirs_exist_ok=True)
    client = ROOT / 'online' / 'android-client' / 'src'
    shutil.copytree(client, sources, dirs_exist_ok=True)
    shutil.copytree(TRANSPORT, sources, dirs_exist_ok=True)
    shutil.copytree(SOURCE / 'resources', resources, dirs_exist_ok=True)
    bridge = sources / 'com' / 'codex' / 'witchweapon' / 'LocalModeBridge.java'
    prepare_bridge(bridge)
    application = sources / 'com' / 'codex' / 'witchweapon' / 'OfflineApplication.java'
    prepare_application(application)
    shutil.copyfile(ROOT / 'online' / 'android-client' / 'draw-bridge' / 'DrawRequestIdempotency.java',
                    application.with_name('DrawRequestIdempotency.java'))
    assets = output / 'assets' / 'ios-port'
    assets.mkdir(parents=True)
    response_file = resources / 'offline_responses.json'
    responses = json.loads(response_file.read_text(encoding='utf-8'))
    metadata_file = ROOT / 'online' / 'server' / 'admin' / 'catalog_metadata.json'
    metadata = json.loads(metadata_file.read_text(encoding='utf-8'))['items']
    catalog = responses['_catalog']
    materials = []
    for item_id, entry in sorted(metadata.items()):
        expected_type = MATERIAL_TYPES.get(entry.get('category'))
        if expected_type is None:
            continue
        definition = catalog['items'].get(item_id, {})
        cap = definition.get('max_stack')
        if definition.get('item_type') != expected_type or type(cap) is not int or cap <= 0:
            raise ValueError(f'Missing type or legal stack cap for material {item_id}')
        if any(definition.get(field) for field in ('stamina', 'act_stamina', 'servant_exp', 'rewards')):
            raise ValueError(f'Material {item_id} also has a consumable effect')
        materials.append(item_id)
    if not materials:
        raise ValueError('The offline starter material list is empty')
    catalog['offlineStarterMaterialIds'] = materials
    response_file.write_text(json.dumps(responses, ensure_ascii=False) + '\n', encoding='utf-8')
    shutil.copyfile(response_file, assets / 'offline_responses.json')
    server = sources / 'com' / 'codex' / 'witchweapon' / 'StandaloneServer.java'
    text = server.read_text(encoding='utf-8')
    text = replace_once(text, 'import com.sun.net.httpserver.*;',
                        'import com.codex.witchweapon.transport.HttpExchange;')
    text = replace_once(text, '    private StandaloneServer(Path responsePath, Path data, int port, String secret)',
                        '    public StandaloneServer(Path responsePath, Path data, int port, String secret)')
    text = replace_once(text, '    private void handle(HttpExchange e) throws IOException {',
                        '    public void handle(HttpExchange e) throws IOException {')
    text = replace_once(text, '            save = new LocalSave(directory.toFile());',
                        '            save = new LocalSave(directory.toFile(), responses.optJSONObject("_catalog"));')
    text = replace_once(text, 'catch (Exception ex) { System.err.println("INTERNAL_ERROR " + ex.getClass().getSimpleName()); reply = error(500,"internal_error"); }',
                        'catch (Exception ex) { System.err.println("INTERNAL_ERROR " + ex.getClass().getSimpleName() + ": " + ex.getMessage()); ex.printStackTrace(System.err); reply = error(500,"internal_error"); }')
    marker = '    public static void main(String[] args) throws Exception {'
    if text.count(marker) != 1:
        raise ValueError('Unexpected upstream server entry point')
    text = text[:text.index(marker)] + '}\n'
    server.write_text(text, encoding='utf-8')
    atomic_file = sources / 'com' / 'codex' / 'witchweapon' / 'host' / 'AtomicFile.java'
    af_text = atomic_file.read_text(encoding='utf-8')
    af_text = replace_once(af_text,
        '        if(!Files.getFileStore(directory).supportsFileAttributeView("posix"))return;\n'
        '        try(FileChannel channel=FileChannel.open(directory,StandardOpenOption.READ)){\n'
        '            channel.force(true);\n'
        '        }',
        '        try(FileChannel channel=FileChannel.open(directory,StandardOpenOption.READ)){\n'
        '            channel.force(true);\n'
        '        } catch (IOException | SecurityException ignored) { }')
    atomic_file.write_text(af_text, encoding='utf-8')


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    prepare(args.output)


if __name__ == '__main__':
    main()
