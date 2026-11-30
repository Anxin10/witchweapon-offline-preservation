#!/usr/bin/env python3
"""Prepare the dual-zone Android bridge to call the embedded gameplay core."""
from pathlib import Path


def replace_once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError('Unexpected client source: ' + old)
    return source.replace(old, new, 1)


def patch_application(source: str) -> str:
    return replace_once(source,
        '        super.onCreate();\n',
        '        super.onCreate();\n'
        '        try { LocalModeBridge.initialize(this); }\n'
        '        catch (IOException failure) { throw new IllegalStateException("Embedded gameplay startup failed", failure); }\n')


def patch_bridge(source: str) -> str:
    source = replace_once(source, '    private LocalModeBridge() { }\n',
        '    private static volatile EmbeddedGameService embedded;\n'
        '    private LocalModeBridge() { }\n'
        '    static void initialize(android.content.Context context) throws IOException {\n'
        '        embedded = EmbeddedCoreBootstrap.start(context);\n'
        '    }\n')
    begin = '    private static Reply request(String method, String target, String contentType, byte[] body,\n'
    end = '    private static byte[] readBounded(InputStream input, int limit) throws IOException {\n'
    if source.count(begin) != 1 or source.count(end) != 1:
        raise ValueError('Unexpected local bridge request implementation')
    start, stop = source.index(begin), source.index(end)
    replacement = '''    private static Reply request(String method, String target, String contentType, byte[] body,
                                 int limit) throws IOException {
        EmbeddedGameService service = embedded;
        if (service == null) throw new IOException("Embedded gameplay service has not started");
        EmbeddedGameService.Response response = service.request(method, target, contentType, body);
        if (response.body.length > limit) throw new IOException("Local response too large");
        return new Reply(response.status, response.contentType, response.body);
    }

'''
    return source[:start] + replacement + source[stop:]


def prepare_bridge(destination: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    source = (root / 'local-mode' / 'LocalModeBridge.java').read_text(encoding='utf-8')
    destination.write_text(patch_bridge(source), encoding='utf-8')
