package com.example.federationfilesystemagent.config;

import com.example.federationfilesystemagent.business.McpToolExecutionTracker;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Arrays;
import java.util.Objects;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

@Configuration
public class ChatClientConfiguration {

    private static final Logger LOGGER = LoggerFactory.getLogger(ChatClientConfiguration.class);
    private static final int LOG_PREVIEW_LIMIT = 700;
    private static final Pattern PARENT_DIR_MISSING_PATTERN =
            Pattern.compile("Parent directory does not exist:\\s*([^,\\]\\r\\n]+)");

    @Bean
    public ChatClient filesystemChatClient(
            ChatClient.Builder chatClientBuilder,
            ToolCallbackProvider mcpTools,
            @Value("${spring.ai.ollama.chat.options.model}") String model,
            @Value("${spring.ai.ollama.base-url}") String ollamaBaseUrl
    ) {
        LOGGER.info("Filesystem agent LLM configured: provider='ollama', model='{}', baseUrl='{}'.", model, ollamaBaseUrl);
        LOGGER.info("Registering MCP tool callback provider for Filesystem agent (lazy tool discovery).");

        ToolCallbackProvider loggingProvider = () -> {
            ToolCallback[] discoveredTools = mcpTools.getToolCallbacks();
            LOGGER.info("Discovered {} MCP tool callbacks for Filesystem agent.", discoveredTools.length);
            return Arrays.stream(discoveredTools)
                    .map(LoggingToolCallback::new)
                    .toArray(ToolCallback[]::new);
        };

        return chatClientBuilder.defaultToolCallbacks(loggingProvider).build();
    }

    private static final class LoggingToolCallback implements ToolCallback {

        private static final Logger TOOL_LOGGER = LoggerFactory.getLogger("mcp.tool.execution.filesystem");
        private final ToolCallback delegate;

        private LoggingToolCallback(ToolCallback delegate) {
            this.delegate = Objects.requireNonNull(delegate, "delegate");
        }

        @Override
        public org.springframework.ai.tool.definition.ToolDefinition getToolDefinition() {
            return delegate.getToolDefinition();
        }

        @Override
        public org.springframework.ai.tool.metadata.ToolMetadata getToolMetadata() {
            return delegate.getToolMetadata();
        }

        @Override
        public String call(String toolInput) {
            return execute(toolInput, null);
        }

        @Override
        public String call(String toolInput, ToolContext toolContext) {
            return execute(toolInput, toolContext);
        }

        private String execute(String toolInput, ToolContext toolContext) {
            String toolName = safeToolName(delegate);
            String contextKeys = toolContext == null ? "[]" : toolContext.getContext().keySet().toString();

            TOOL_LOGGER.info("Tool call START name='{}' input={} contextKeys={}", toolName, preview(toolInput), contextKeys);
            McpToolExecutionTracker.recordAttempt();

            try {
                String result = toolContext == null ? delegate.call(toolInput) : delegate.call(toolInput, toolContext);
                McpToolExecutionTracker.recordSuccess();
                TOOL_LOGGER.info("Tool call END name='{}' output={}", toolName, preview(result));
                return result;
            }
            catch (RuntimeException ex) {
                if (shouldRetryAfterParentCreation(ex)) {
                    Path missingParent = extractMissingParentPath(ex.getMessage());
                    if (missingParent != null) {
                        try {
                            Files.createDirectories(missingParent);
                            TOOL_LOGGER.warn(
                                    "Tool auto-heal: created missing parent '{}' locally before retrying '{}'.",
                                    missingParent,
                                    toolName
                            );

                            String retryResult = toolContext == null ? delegate.call(toolInput) : delegate.call(toolInput, toolContext);
                            McpToolExecutionTracker.recordSuccess();
                            TOOL_LOGGER.info(
                                    "Tool call END name='{}' output={} retry=auto-heal-parent",
                                    toolName,
                                    preview(retryResult)
                            );
                            return retryResult;
                        }
                        catch (IOException ioEx) {
                            TOOL_LOGGER.warn(
                                    "Tool auto-heal failed to create missing parent '{}' for '{}': {}",
                                    missingParent,
                                    toolName,
                                    ioEx.getMessage()
                            );
                        }
                        catch (RuntimeException retryEx) {
                            McpToolExecutionTracker.recordError();
                            TOOL_LOGGER.error(
                                    "Tool call ERROR name='{}' message='{}' retry=auto-heal-parent",
                                    toolName,
                                    retryEx.getMessage(),
                                    retryEx
                            );
                            throw retryEx;
                        }
                    }
                }

                McpToolExecutionTracker.recordError();
                TOOL_LOGGER.error("Tool call ERROR name='{}' message='{}'", toolName, ex.getMessage(), ex);
                throw ex;
            }
        }

        private static boolean shouldRetryAfterParentCreation(RuntimeException ex) {
            String message = ex.getMessage();
            return message != null && message.contains("Parent directory does not exist:");
        }

        private static Path extractMissingParentPath(String errorMessage) {
            if (errorMessage == null || errorMessage.isBlank()) {
                return null;
            }

            Matcher matcher = PARENT_DIR_MISSING_PATTERN.matcher(errorMessage);
            if (!matcher.find()) {
                return null;
            }

            String rawPath = matcher.group(1).trim();
            if (rawPath.isBlank()) {
                return null;
            }

            try {
                return Paths.get(rawPath).normalize();
            }
            catch (Exception ignored) {
                return null;
            }
        }

        private static String safeToolName(ToolCallback callback) {
            try {
                return callback.getToolDefinition().name();
            }
            catch (Exception ex) {
                return callback.getClass().getSimpleName();
            }
        }

        private static String preview(String value) {
            if (value == null || value.isBlank()) {
                return "<empty>";
            }

            String compact = value.replace("\n", " ").replace("\r", " ").trim();
            if (compact.length() <= LOG_PREVIEW_LIMIT) {
                return compact;
            }
            return compact.substring(0, LOG_PREVIEW_LIMIT) + "...(truncated)";
        }
    }
}
