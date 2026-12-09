package com.example.federationorchestratoragent.config;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    private static final Logger LOGGER = LoggerFactory.getLogger(ChatClientConfiguration.class);

    @Bean
    public ChatClient orchestratorChatClient(
            ChatClient.Builder chatClientBuilder,
            @Value("${spring.ai.ollama.chat.options.model}") String model,
            @Value("${spring.ai.ollama.base-url}") String ollamaBaseUrl
    ) {
        LOGGER.info("Orchestrator agent LLM configured: provider='ollama', model='{}', baseUrl='{}'.", model, ollamaBaseUrl);
        return chatClientBuilder.build();
    }
}
