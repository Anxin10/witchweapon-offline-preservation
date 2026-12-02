#!/usr/bin/env python3
"""Prepare the preserved gameplay core for an Android transport.

The generated sources retain the upstream request handler and game logic. The
JDK-only HTTP listener is replaced by an exchange interface implemented by the
embedding app. Inputs are never edited.
"""
from pathlib import Path
import argparse
import shutil
from patch_embedded_client import prepare_application, prepare_bridge

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'online' / 'legacy-server'
TRANSPORT = ROOT / 'ios-port' / 'src'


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
    shutil.copyfile(resources / 'offline_responses.json', assets / 'offline_responses.json')
    server = sources / 'com' / 'codex' / 'witchweapon' / 'StandaloneServer.java'
    text = server.read_text(encoding='utf-8')
    text = replace_once(text, 'import com.sun.net.httpserver.*;',
                        'import com.codex.witchweapon.transport.HttpExchange;')
    text = replace_once(text, '    private StandaloneServer(Path responsePath, Path data, int port, String secret)',
                        '    public StandaloneServer(Path responsePath, Path data, int port, String secret)')
    text = replace_once(text, '    private void handle(HttpExchange e) throws IOException {',
                        '    public void handle(HttpExchange e) throws IOException {')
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
