package com.example.federationbrowseragent.business;

import com.example.federationbrowseragent.model.BrowserTaskRequest;
import com.example.federationbrowseragent.model.BrowserTaskResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.Objects;
import java.util.stream.Collectors;

@Service
public class BrowserAssistantService {

    private static final Logger LOGGER = LoggerFactory.getLogger(BrowserAssistantService.class);

    private final ChatClient chatClient;
    private final BrowserPromptFactory promptFactory;
    private final BrowserRuntimeBootstrap runtimeBootstrap;

    public BrowserAssistantService(
            ChatClient chatClient,
            BrowserPromptFactory promptFactory,
            BrowserRuntimeBootstrap runtimeBootstrap
    ) {
        this.chatClient = Objects.requireNonNull(chatClient, "chatClient");
        this.promptFactory = Objects.requireNonNull(promptFactory, "promptFactory");
        this.runtimeBootstrap = Objects.requireNonNull(runtimeBootstrap, "runtimeBootstrap");
    }

    public BrowserTaskResponse execute(BrowserTaskRequest request) {
        Objects.requireNonNull(request, "request");

        runtimeBootstrap.ensureReady();
        LOGGER.info("Browser agent executing task: {}", request.task());

        McpToolExecutionTracker.reset();
        try {
            ChatResponse chatResponse = chatClient.prompt()
                    .system(promptFactory.systemPrompt())
                    .user(promptFactory.userPrompt(request.task()))
                    .call()
                    .chatResponse();

            AssistantMessage assistantMessage = chatResponse != null && chatResponse.getResult() != null
                    ? chatResponse.getResult().getOutput()
                    : null;
            String answer = assistantMessage == null ? "" : assistantMessage.getText();

            LOGGER.info(
                    "Browser final message: hasToolCalls={}, toolCallCount={}, textChars={}",
                    chatResponse != null && chatResponse.hasToolCalls(),
                    assistantMessage == null ? 0 : assistantMessage.getToolCalls().size(),
                    answer == null ? 0 : answer.length()
            );

            int toolAttempts = McpToolExecutionTracker.attemptCount();
            int successfulToolCalls = McpToolExecutionTracker.successCount();
            int failedToolCalls = McpToolExecutionTracker.errorCount();
            String lastToolError = McpToolExecutionTracker.lastErrorMessage();
            String normalizedAnswer = answer == null ? "" : answer.trim();

            LOGGER.info(
                    "Browser MCP execution stats: attempts={}, successful={}, failed={}, lastError={}",
                    toolAttempts,
                    successfulToolCalls,
                    failedToolCalls,
                    lastToolError == null || lastToolError.isBlank() ? "<none>" : lastToolError
            );
            if (successfulToolCalls == 0) {
                throw new IllegalStateException(
                        "Browser agent returned without successful MCP tool execution. lastToolError="
                                + (lastToolError == null ? "<none>" : lastToolError)
                );
            }

            if (normalizedAnswer.isBlank()) {
                String evidence = McpToolExecutionTracker.successfulEvidence(8, 1800);
                LOGGER.warn(
                        "Browser final text was empty after successful MCP calls. Running recovery synthesis without tools. evidenceChars={}",
                        evidence.length()
                );

                String recoveredAnswer = chatClient.prompt()
                        .system(promptFactory.recoverySystemPrompt())
                        .user(promptFactory.recoveryUserPrompt(request.task(), evidence))
                        .toolCallbacks(new ToolCallback[0])
                        .call()
                        .content();

                normalizedAnswer = recoveredAnswer == null ? "" : recoveredAnswer.trim();
                LOGGER.info("Browser recovery synthesis finished: textChars={}", normalizedAnswer.length());
            }

            if (normalizedAnswer.isBlank()) {
                throw new IllegalStateException(
                        "Browser agent returned an empty answer after recovery. lastToolError="
                                + (lastToolError == null ? "<none>" : lastToolError)
                );
            }

            if (assistantMessage != null && !assistantMessage.getToolCalls().isEmpty()) {
                String toolCalls = assistantMessage.getToolCalls()
                        .stream()
                        .map(call -> call.name() + "(" + call.arguments() + ")")
                        .collect(Collectors.joining(", "));
                LOGGER.info("Browser final message toolCalls: {}", toolCalls);
            }

            LOGGER.info("Browser agent finished task.");
            return new BrowserTaskResponse(request.task(), normalizedAnswer, Instant.now());
        }
        finally {
            McpToolExecutionTracker.clear();
        }
    }
}
