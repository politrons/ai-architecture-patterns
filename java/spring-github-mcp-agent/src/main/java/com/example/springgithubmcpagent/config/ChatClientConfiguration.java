package com.example.springgithubmcpagent.config;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Creates the chat client used by the HTTP layer and attaches the discovered MCP tools as default
 * tools for this application.
 */
@Configuration
public class ChatClientConfiguration {

    private static final Logger LOGGER = LoggerFactory.getLogger(ChatClientConfiguration.class);

    /**
     * Builds the shared chat client used by the application. The MCP tool callbacks discovered from
     * the configured GitHub connection are registered as default tools because this module is
     * dedicated to GitHub repository analysis.
     *
     * @param chatClientBuilder auto-configured Spring AI chat client builder
     * @param mcpTools tool provider backed by the configured MCP client connections
     * @return chat client ready to invoke Ollama and call GitHub MCP tools
     */
    @Bean
    public ChatClient githubChatClient(ChatClient.Builder chatClientBuilder, ToolCallbackProvider mcpTools) {
        LOGGER.info("Registering {} MCP tool callbacks for the GitHub agent.", mcpTools.getToolCallbacks().length);
        return chatClientBuilder
                .defaultToolCallbacks(mcpTools)
                .build();
    }
}
