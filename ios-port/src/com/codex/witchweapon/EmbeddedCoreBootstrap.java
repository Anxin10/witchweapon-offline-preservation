package com.codex.witchweapon;

import android.content.Context;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

/** Starts one gameplay core using the guest app's own private files directory. */
final class EmbeddedCoreBootstrap {
    private static EmbeddedGameService service;

    private EmbeddedCoreBootstrap() { }

    static synchronized EmbeddedGameService start(Context context) throws IOException {
        if (service != null) return service;
        File root = new File(context.getFilesDir(), "embedded-gameplay");
        if (!root.isDirectory() && !root.mkdirs()) throw new IOException("Cannot create gameplay directory");
        Path source = root.toPath().resolve("offline-responses.json");
        Path temporary = Files.createTempFile(root.toPath(), "responses-", ".tmp");
        try {
            try (InputStream input = context.getAssets().open("ios-port/offline_responses.json")) {
                Files.copy(input, temporary, StandardCopyOption.REPLACE_EXISTING);
            }
            Files.move(temporary, source, StandardCopyOption.REPLACE_EXISTING,
                    StandardCopyOption.ATOMIC_MOVE);
            EmbeddedGameService started = new EmbeddedGameService(source, root.toPath().resolve("data"));
            service = started;
            return started;
        } catch (Exception failure) {
            throw new IOException("Cannot start embedded gameplay service", failure);
        } finally {
            Files.deleteIfExists(temporary);
        }
    }
}
