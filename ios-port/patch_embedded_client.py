#!/usr/bin/env python3
"""Prepare the dual-zone Android bridge to call the embedded gameplay core."""
from pathlib import Path
import sys


def replace_once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError('Unexpected client source: ' + old)
    return source.replace(old, new, 1)


def patch_application(source: str) -> str:
    source = replace_once(source,
        '        super.onCreate();\n',
        '        super.onCreate();\n'
        '        try { LocalModeBridge.initialize(this); }\n'
        '        catch (IOException failure) { throw new IllegalStateException("Embedded gameplay startup failed", failure); }\n')
    for signature in (
        '    private Reply route(String method, String target, String contentType, byte[] body) {\n',
        '    private Reply routeLocalGame(String method, String target, String contentType, byte[] body) {\n',
    ):
        source = replace_once(source, signature,
            signature + '        if (LocalModeBridge.isEmbedded()) return routeEmbedded(method, target, contentType, body);\n')
    anchor = '    private static boolean isVersionRoute(String path) {\n'
    helper = '''    private Reply routeEmbedded(String method, String target, String contentType, byte[] body) {
        int query = target.indexOf('?');
        String path = query < 0 ? target : target.substring(0, query);
        if (query >= 0) return new Reply(400, "text/plain; charset=utf-8", bytes("Query unsupported"));
        boolean bootstrap = isVersionRoute(path) || path.endsWith(".env") || path.endsWith(".mapping");
        if (bootstrap || path.equals("/account/test/ok") || path.equals("/Notice/fetchContent")
                || path.equals("/misc/getLeancloudInfo")) return localReply(path, bootstrap, false);
        if (path.equals("/account/user/logout") && "POST".equals(method))
            return new Reply(200, "application/json; charset=utf-8", bytes("{\\"Ecode\\":\\"\\",\\"Value\\":{}}"));
        try {
            if (!path.startsWith("/account/")) switchToLocalMirror();
            LocalModeBridge.Reply response = LocalModeBridge.requestGame(method, path, contentType, body);
            if (!path.startsWith("/account/") && "POST".equals(method)
                    && response.status >= 200 && response.status < 300) {
                try { syncLocalMirror(); }
                catch (IOException failure) {
                    synchronized (zoneMirrorLock) { localMirrorActive = false; }
                    Log.e("WitchOffline", "Cannot refresh local mirror", failure);
                }
            }
            return new Reply(response.status, response.contentType, response.body);
        } catch (IOException failure) {
            Log.e("WitchOffline", "Embedded gameplay request failed", failure);
            return new Reply(503, "text/plain; charset=utf-8", bytes("Local service unavailable"));
        }
    }

'''
    source = replace_once(source,
        '        } catch (IOException failed) {\n            // Fail closed. The original game will see a connection error.\n',
        '        } catch (IOException failed) {\n            Log.e("WitchOffline", "Local listener failed", failed);\n')
    return replace_once(source, anchor, helper + anchor)


def patch_bridge(source: str) -> str:
    source = replace_once(source, '    private LocalModeBridge() { }\n',
        '    private static volatile EmbeddedGameService embedded;\n'
        '    private LocalModeBridge() { }\n'
        '    static void initialize(android.content.Context context) throws IOException {\n'
        '        embedded = EmbeddedCoreBootstrap.start(context);\n'
        '    }\n'
        '    static boolean isEmbedded() { return embedded != null; }\n')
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


def prepare_application(destination: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / 'local-mode'))
    import patch_server_list_mode

    original = root / 'online' / 'android-client' / 'src' / 'com' / 'codex' / 'witchweapon' / 'OfflineApplication.java'
    source = patch_server_list_mode.patch(original.read_bytes()).decode('utf-8')
    source = replace_once(source, '        gameActivity = activity;\n',
                          '        gameActivity = activity;\n        LotteryTouchTrace.attach(activity);\n')
    source = replace_once(source,
        '                        byte[] forwardedBody = appendBattleEnergy(path, contentType, body);',
        '                        byte[] forwardedBody = DrawRequestIdempotency.append(path, contentType, '
        'appendBattleEnergy(path, contentType, body));')
    source = replace_once(source,
        '                    if (status >= 200 && status < 300 && "POST".equals(method)) refreshMirrorAsync();',
        '                    if (status >= 200 && status < 300 && "POST".equals(method)) {\n'
        '                        DrawRequestIdempotency.confirm(path, body);\n'
        '                        refreshMirrorAsync();\n'
        '                    }')
    destination.write_text(patch_application(source), encoding='utf-8')
