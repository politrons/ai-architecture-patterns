package com.example.federationbrowseragent.business;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Prepares local Playwright browser binaries outside MCP stdio process.
 * This avoids polluting MCP stdout with non-JSON messages.
 */
@Component
public class BrowserRuntimeBootstrap {

    private static final Logger LOGGER = LoggerFactory.getLogger(BrowserRuntimeBootstrap.class);

    private final boolean preinstallEnabled;
    private final String preinstallCommand;
    private final Duration preinstallTimeout;

    private final AtomicBoolean runtimeReady = new AtomicBoolean(false);
    private final Object lock = new Object();

    public BrowserRuntimeBootstrap(
            @Value("${federation.browser.preinstall.enabled:true}") boolean preinstallEnabled,
            @Value("${federation.browser.preinstall.command:npx -y playwright install firefox}") String preinstallCommand,
            @Value("${federation.browser.preinstall.timeout:15m}") Duration preinstallTimeout
    ) {
        this.preinstallEnabled = preinstallEnabled;
        this.preinstallCommand = preinstallCommand;
        this.preinstallTimeout = preinstallTimeout;
    }

    public void ensureReady() {
        if (!preinstallEnabled || runtimeReady.get()) {
            return;
        }

        synchronized (lock) {
            if (!preinstallEnabled || runtimeReady.get()) {
                return;
            }

            LOGGER.info(
                    "Browser runtime preinstall enabled. command='{}', timeout='{}'.",
                    preinstallCommand,
                    preinstallTimeout
            );

            Instant startedAt = Instant.now();

            try {
                Process process = new ProcessBuilder("/bin/sh", "-c", preinstallCommand)
                        .redirectErrorStream(true)
                        .start();

                try (BufferedReader reader = new BufferedReader(
                        new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
                    String line;
                    while ((line = reader.readLine()) != null) {
                        LOGGER.info("Browser runtime preinstall: {}", line);
                    }
                }

                boolean finished = process.waitFor(preinstallTimeout.toMillis(), TimeUnit.MILLISECONDS);
                if (!finished) {
                    process.destroyForcibly();
                    throw new IllegalStateException(
                            "Browser runtime preinstall timed out after " + preinstallTimeout.toMillis() + " ms."
                    );
                }

                int exitCode = process.exitValue();
                long durationMs = Duration.between(startedAt, Instant.now()).toMillis();
                LOGGER.info("Browser runtime preinstall finished. exitCode={}, durationMs={}.", exitCode, durationMs);

                if (exitCode != 0) {
                    throw new IllegalStateException("Browser runtime preinstall failed with exit code " + exitCode + ".");
                }

                runtimeReady.set(true);
            }
            catch (IOException ex) {
                throw new IllegalStateException("Browser runtime preinstall I/O error: " + ex.getMessage(), ex);
            }
            catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Browser runtime preinstall interrupted.", ex);
            }
        }
    }
}
