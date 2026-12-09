package com.example.springcloudflaremcpagent.config;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.webclient.WebClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

/**
 * Creates the chat client used by the HTTP layer and attaches the discovered Cloudflare MCP tools
 * as default tools for this application.
 */
@Configuration
@EnableConfigurationProperties(CloudflareMcpProperties.class)
public class CloudflareChatClientConfiguration {

    private static final Logger LOGGER = LoggerFactory.getLogger(CloudflareChatClientConfiguration.class);
    private static final int LOG_PREVIEW_LIMIT = 700;
    private static final Set<String> API_CODE_MODE_TOOLS = Set.of("search", "execute");

    /**
     * Builds the shared chat client used by the application. The MCP tool callbacks discovered from
     * the configured Cloudflare connections are registered as default tools because this module is
     * dedicated to Cloudflare operations and documentation analysis.
     *
     * @param chatClientBuilder auto-configured Spring AI chat client builder
     * @param mcpTools tool provider backed by the configured MCP client connections
     * @return chat client ready to invoke Ollama and call Cloudflare MCP tools
     */
    @Bean
    public ChatClient cloudflareChatClient(
            ChatClient.Builder chatClientBuilder,
            ToolCallbackProvider mcpTools,
            @Value("${spring.ai.ollama.chat.options.model}") String model,
            @Value("${spring.ai.ollama.base-url}") String ollamaBaseUrl
    ) {
        LOGGER.info(
                "Cloudflare agent LLM configured: provider='ollama', model='{}', baseUrl='{}'.",
                model,
                ollamaBaseUrl
        );

        ToolCallback[] discoveredTools = mcpTools.getToolCallbacks();
        LOGGER.info("Registering {} MCP tool callbacks for the Cloudflare agent.", discoveredTools.length);
        logDiscoveredTools(discoveredTools);

        List<ToolCallback> selectedTools = Arrays.stream(discoveredTools)
                .filter(this::isApiCodeModeTool)
                .toList();
        LOGGER.info("Selected {} MCP tool callbacks for runtime: {}", selectedTools.size(),
                selectedTools.stream().map(tool -> tool.getToolDefinition().name()).toList());

        if (selectedTools.size() != API_CODE_MODE_TOOLS.size()) {
            LOGGER.warn("Expected API code-mode tools {} but resolved {}. Tool calling may fail.",
                    API_CODE_MODE_TOOLS,
                    selectedTools.stream().map(tool -> tool.getToolDefinition().name()).toList());
        }

        ToolCallback[] instrumentedTools = selectedTools.stream()
                .map(LoggingToolCallback::new)
                .toArray(ToolCallback[]::new);

        return chatClientBuilder
                .defaultToolCallbacks(instrumentedTools)
                .build();
    }

    private boolean isApiCodeModeTool(ToolCallback tool) {
        if (tool == null || tool.getToolDefinition() == null) {
            return false;
        }
        return API_CODE_MODE_TOOLS.contains(tool.getToolDefinition().name());
    }



    private void logDiscoveredTools(ToolCallback[] tools) {
        for (ToolCallback tool : tools) {
            if (tool == null || tool.getToolDefinition() == null) {
                continue;
            }

            var definition = tool.getToolDefinition();
            String schema = definition.inputSchema();

            LOGGER.info(
                    "MCP tool discovered: name='{}', description='{}', schemaChars={}",
                    definition.name(),
                    truncate(definition.description()),
                    schema == null ? 0 : schema.length()
            );
            LOGGER.info("MCP tool '{}' inputSchema preview: {}", definition.name(), truncate(schema));
            LOGGER.debug("MCP tool '{}' full inputSchema: {}", definition.name(), schema);
        }
    }

    private String truncate(String value) {
        if (value == null || value.isBlank()) {
            return "<empty>";
        }

        String compact = value.replace("\n", " ").replace("\r", " ").trim();
        if (compact.length() <= LOG_PREVIEW_LIMIT) {
            return compact;
        }
        return compact.substring(0, LOG_PREVIEW_LIMIT) + "...(truncated)";
    }

    /**
     * Creates the WebClient customizer used by Spring AI's streamable-HTTP MCP transport.
     *
     * @param properties validated Cloudflare MCP properties
     * @return customizer that adds the Cloudflare bearer token to outgoing MCP requests
     */
    @Bean
    public WebClientCustomizer cloudflareMcpRequestCustomizer(CloudflareMcpProperties properties) {
        return new CloudflareBearerTokenRequestCustomizer(properties.apiToken());
    }

    /**
     * Decorates a tool callback with execution logs to prove whether tool calls are actually
     * triggered by the model.
     */
    private static final class LoggingToolCallback implements ToolCallback {

        private static final Logger TOOL_LOGGER = LoggerFactory.getLogger("mcp.tool.execution");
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

            TOOL_LOGGER.info(
                    "Tool call START name='{}' input={} contextKeys={}",
                    toolName,
                    preview(toolInput),
                    contextKeys
            );

            try {
                String result = toolContext == null ? delegate.call(toolInput) : delegate.call(toolInput, toolContext);
                TOOL_LOGGER.info("Tool call END name='{}' output={}", toolName, preview(result));
                return result;
            }
            catch (RuntimeException ex) {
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
