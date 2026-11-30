package com.codex.witchweapon.transport;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;

/** The request and response operations used by the preserved gameplay service. */
public abstract class HttpExchange implements AutoCloseable {
    public abstract Headers getRequestHeaders();
    public abstract Headers getResponseHeaders();
    public abstract URI getRequestURI();
    public abstract String getRequestMethod();
    public abstract InetSocketAddress getRemoteAddress();
    public abstract InputStream getRequestBody();
    public abstract OutputStream getResponseBody();
    public abstract void sendResponseHeaders(int status, long length) throws IOException;
    @Override public abstract void close();
}
