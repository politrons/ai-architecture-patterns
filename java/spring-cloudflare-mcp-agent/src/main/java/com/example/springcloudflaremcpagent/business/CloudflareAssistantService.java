package com.example.springcloudflaremcpagent.business;

import com.example.springcloudflaremcpagent.model.CloudflareAnswerResponse;
import com.example.springcloudflaremcpagent.model.CloudflareQuestionRequest;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.Objects;
import java.util.stream.Collectors;

/**
 * Main business workflow for answering Cloudflare questions through Ollama plus Cloudflare MCP
 * tools.
 *
 * Spring wires the {@link ChatClient} injected into this service in two layers:
 *
 * 1. Spring AI reads the DSL-style configuration in `application.yml`, especially:
 *    - `spring.ai.model.chat=ollama`
 *    - `spring.ai.ollama.*`
 *    - `spring.ai.mcp.client.streamable-http.*`
 *
 * 2. From that configuration, Spring Boot auto-configures the lower-level infrastructure:
 *    - the Ollama chat model used as the LLM backend
 *    - the remote MCP client connections used to discover Cloudflare tools
 *    - a {@link ChatClient.Builder} bean
 *
 * 3. Our custom configuration in
 *    `com.example.springcloudflaremcpagent.config.CloudflareChatClientConfiguration`
 *    receives that auto-configured {@link ChatClient.Builder}, attaches the MCP tool callbacks,
 *    and finally builds the {@link ChatClient} bean that this service consumes.
 */
@Service
public class CloudflareAssistantService {

    private static final Logger LOGGER = LoggerFactory.getLogger(CloudflareAssistantService.class);

    private final ChatClient chatClient;
    private final CloudflarePromptFactory promptFactory;
    private final String model;
    private final String ollamaBaseUrl;

    /**
     * Creates the service that coordinates prompt creation and model execution.
     *
     * @param chatClient Spring AI chat client already configured with Cloudflare MCP tool callbacks
     * @param promptFactory prompt builder that scopes each request to a Cloudflare target
     */
    public CloudflareAssistantService(
            ChatClient chatClient,
            CloudflarePromptFactory promptFactory,
            @Value("${spring.ai.ollama.chat.options.model}") String model,
            @Value("${spring.ai.ollama.base-url}") String ollamaBaseUrl
    ) {
        this.chatClient = Objects.requireNonNull(chatClient, "chatClient");
        this.promptFactory = Objects.requireNonNull(promptFactory, "promptFactory");
        this.model = Objects.requireNonNull(model, "model");
        this.ollamaBaseUrl = Objects.requireNonNull(ollamaBaseUrl, "ollamaBaseUrl");
    }

    /**
     * Answers a Cloudflare question by sending the request to the LLM and allowing the model to
     * call Cloudflare MCP tools as needed.
     *
     * @param request scope and question submitted by the caller
     * @return answer payload containing the original request values and the generated answer
     */
    public CloudflareAnswerResponse answer(CloudflareQuestionRequest request) {
        Objects.requireNonNull(request, "request");

        LOGGER.info("Answering Cloudflare MCP request for scope '{}' with question '{}'.",
                request.scope(),
                request.question());
        LOGGER.info("Cloudflare request runtime LLM: provider='ollama', model='{}', baseUrl='{}'.",
                model,
                ollamaBaseUrl);

        ChatResponse chatResponse = chatClient.prompt()
                .system(promptFactory.systemPrompt())
                .user(promptFactory.userPrompt(request.scope(), request.question()))
                .toolNames("search", "execute")
                .call()
                .chatResponse();

        AssistantMessage assistantMessage = chatResponse != null && chatResponse.getResult() != null
                ? chatResponse.getResult().getOutput()
                : null;
        String rawAnswer = assistantMessage == null ? "" : assistantMessage.getText();

        LOGGER.info(
                "LLM final message: hasToolCalls={}, toolCallCount={}, textChars={}",
                chatResponse != null && chatResponse.hasToolCalls(),
                assistantMessage == null ? 0 : assistantMessage.getToolCalls().size(),
                rawAnswer == null ? 0 : rawAnswer.length()
        );

        if (assistantMessage != null && !assistantMessage.getToolCalls().isEmpty()) {
            String toolCalls = assistantMessage.getToolCalls()
                    .stream()
                    .map(call -> call.name() + "(" + call.arguments() + ")")
                    .collect(Collectors.joining(", "));
            LOGGER.info("LLM final message toolCalls: {}", toolCalls);
        }

        String answer = rawAnswer == null ? "" : rawAnswer.trim();

        LOGGER.info("Completed Cloudflare MCP request for scope '{}'.", request.scope());
        return new CloudflareAnswerResponse(
                request.scope(),
                request.question(),
                answer,
                Instant.now()
        );
    }
}
