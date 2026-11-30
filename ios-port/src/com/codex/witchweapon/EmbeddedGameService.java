package com.codex.witchweapon;

import com.codex.witchweapon.transport.Headers;
import com.codex.witchweapon.transport.HttpExchange;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import org.json.JSONObject;

/** Adapts the preserved gameplay service to one local account in this process. */
public final class EmbeddedGameService {
    private static final String ACCOUNT = "local_single_player_01";
    private static final String SECRET = "embedded-gameplay-service-secret-v1";
    private static final Set<String> ACCOUNT_ROUTES = new HashSet<>(Arrays.asList(
        "/account/user/regist", "/account/user/login", "/account/user/tokenlogin",
        "/account/user/token/get", "/account/user/getZone"));
    private final StandaloneServer core;
    private final JSONObject responses;

    public EmbeddedGameService(Path responsePath, Path dataDirectory) throws Exception {
        byte[] input = Files.readAllBytes(responsePath);
        responses = new JSONObject(new String(input, StandardCharsets.UTF_8));
        core = new StandaloneServer(responsePath, dataDirectory, 19876, SECRET);
    }

    public Response request(String method, String target, String contentType, byte[] body)
            throws IOException {
        if (!("GET".equals(method) || "POST".equals(method)) || target == null
                || !target.startsWith("/") || target.indexOf('#') >= 0
                || target.indexOf('\r') >= 0 || target.indexOf('\n') >= 0) {
            throw new IOException("Invalid local request");
        }
        byte[] payload = body == null ? new byte[0] : body;
        if (payload.length > 1024 * 1024) throw new IOException("Local request too large");
        if (ACCOUNT_ROUTES.contains(target)) return accountResponse(target);
        Exchange exchange = new Exchange(method, target, contentType, payload);
        core.handle(exchange);
        Response response = exchange.response();
        if (!"/health".equals(target) || response.status != 200) return response;
        try {
            JSONObject health = new JSONObject(new String(response.body, StandardCharsets.UTF_8));
            health.put("mode", "single-user-local");
            return new Response(200, response.contentType, health.toString().getBytes(StandardCharsets.UTF_8));
        } catch (Exception error) {
            throw new IOException("Invalid gameplay service health", error);
        }
    }

    private Response accountResponse(String target) throws IOException {
        try {
            JSONObject response = responses.getJSONObject(target);
            int status = response.optInt("status", 200);
            String contentType = response.optString("type", "application/json");
            return new Response(status, contentType,
                    response.getString("body").getBytes(StandardCharsets.UTF_8));
        } catch (Exception error) {
            throw new IOException("Missing local account response for " + target, error);
        }
    }

    public static final class Response {
        public final int status;
        public final String contentType;
        public final byte[] body;
        Response(int status, String contentType, byte[] body) {
            this.status = status;
            this.contentType = contentType;
            this.body = body;
        }
    }

    private static final class Exchange extends HttpExchange {
        private final Headers requestHeaders = new Headers();
        private final Headers responseHeaders = new Headers();
        private final URI uri;
        private final String method;
        private final InputStream requestBody;
        private final ByteArrayOutputStream responseBody = new ByteArrayOutputStream();
        private int status;

        Exchange(String method, String target, String contentType, byte[] body) throws IOException {
            this.method = method;
            try { uri = URI.create(target); }
            catch (IllegalArgumentException invalid) { throw new IOException("Invalid request URI", invalid); }
            requestBody = new ByteArrayInputStream(body);
            requestHeaders.set("Content-Length", Integer.toString(body.length));
            if (contentType != null) requestHeaders.set("Content-Type", contentType);
            requestHeaders.set("X-WW-Proxy-Secret", SECRET);
            requestHeaders.set("X-WW-Account-ID", ACCOUNT);
        }
        @Override public Headers getRequestHeaders() { return requestHeaders; }
        @Override public Headers getResponseHeaders() { return responseHeaders; }
        @Override public URI getRequestURI() { return uri; }
        @Override public String getRequestMethod() { return method; }
        @Override public InetSocketAddress getRemoteAddress() { return new InetSocketAddress("127.0.0.1", 1); }
        @Override public InputStream getRequestBody() { return requestBody; }
        @Override public OutputStream getResponseBody() { return responseBody; }
        @Override public void sendResponseHeaders(int code, long length) { status = code; }
        @Override public void close() { }
        Response response() throws IOException {
            if (status == 0) throw new IOException("Gameplay service returned no response");
            String contentType = responseHeaders.getFirst("Content-Type");
            return new Response(status, contentType == null ? "application/octet-stream" : contentType,
                    responseBody.toByteArray());
        }
    }
}
