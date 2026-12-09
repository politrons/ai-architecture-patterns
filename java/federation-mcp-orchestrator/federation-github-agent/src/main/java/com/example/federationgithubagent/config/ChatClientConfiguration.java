package com.example.federationgithubagent.config;

import com.example.federationgithubagent.business.McpToolExecutionTracker;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.Arrays;
import java.util.Objects;

@Configuration
public class ChatClientConfiguration {

    private static final Logger LOGGER = LoggerFactory.getLogger(ChatClientConfiguration.class);
    private static final int LOG_PREVIEW_LIMIT = 700;

    @Bean
    public ChatClient githubChatClient(
            ChatClient.Builder chatClientBuilder,
            ToolCallbackProvider mcpTools,
            @Value("${spring.ai.ollama.chat.options.model}") String model,
            @Value("${spring.ai.ollama.base-url}") String ollamaBaseUrl,
            @Value("${GITHUB_PERSONAL_ACCESS_TOKEN:}") String githubPat,
            @Value("${GITHUB_MCP_LAUNCH_COMMAND:}") String githubMcpLaunchCommand
    ) {
        LOGGER.info("GitHub agent LLM configured: provider='ollama', model='{}', baseUrl='{}'.", model, ollamaBaseUrl);
        if (githubPat == null || githubPat.isBlank()) {
            LOGGER.warn("GITHUB_PERSONAL_ACCESS_TOKEN is not configured. GitHub MCP calls will fail until it is set.");
        }
        LOGGER.info("GitHub MCP launch command: {}", githubMcpLaunchCommand.isBlank() ? "<default>" : githubMcpLaunchCommand);
        LOGGER.info("Registering MCP tool callback provider for GitHub agent (lazy tool discovery).");

        ToolCallbackProvider loggingProvider = () -> {
            ToolCallback[] discoveredTools = mcpTools.getToolCallbacks();
            LOGGER.info("Discovered {} MCP tool callbacks for GitHub agent.", discoveredTools.length);
            return Arrays.stream(discoveredTools)
                    .map(LoggingToolCallback::new)
                    .toArray(ToolCallback[]::new);
        };

        return chatClientBuilder.defaultToolCallbacks(loggingProvider).build();
    }

    private static final class LoggingToolCallback implements ToolCallback {

        private static final Logger TOOL_LOGGER = LoggerFactory.getLogger("mcp.tool.execution.github");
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
                McpToolExecutionTracker.recordSuccess(toolName, preview(toolInput), preview(result));
                TOOL_LOGGER.info("Tool call END name='{}' output={}", toolName, preview(result));
                return result;
            }
            catch (RuntimeException ex) {
                McpToolExecutionTracker.recordError(toolName, preview(toolInput), ex.getMessage());
                TOOL_LOGGER.error("Tool call ERROR name='{}' message='{}'", toolName, ex.getMessage(), ex);
                throw ex;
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
