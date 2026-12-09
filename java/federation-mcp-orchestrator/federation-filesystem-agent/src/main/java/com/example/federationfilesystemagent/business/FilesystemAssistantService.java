package com.example.federationfilesystemagent.business;

import com.example.federationfilesystemagent.model.FilesystemCreateRequest;
import com.example.federationfilesystemagent.model.FilesystemTaskResponse;
import com.example.federationfilesystemagent.model.FilesystemWriteRequest;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.Objects;
import java.util.stream.Collectors;

@Service
public class FilesystemAssistantService {

    private static final Logger LOGGER = LoggerFactory.getLogger(FilesystemAssistantService.class);

    private final ChatClient chatClient;
    private final FilesystemPromptFactory promptFactory;

    public FilesystemAssistantService(ChatClient chatClient, FilesystemPromptFactory promptFactory) {
        this.chatClient = Objects.requireNonNull(chatClient, "chatClient");
        this.promptFactory = Objects.requireNonNull(promptFactory, "promptFactory");
    }

    public FilesystemTaskResponse createFile(FilesystemCreateRequest request) {
        Objects.requireNonNull(request, "request");

        LOGGER.info("Filesystem agent create-file path={}", request.path());
        return executeWithMcpGuarantee(
                "create",
                request.path(),
                promptFactory.createPrompt(request.path(), request.task())
        );
    }

    public FilesystemTaskResponse writeFile(FilesystemWriteRequest request) {
        Objects.requireNonNull(request, "request");

        LOGGER.info("Filesystem agent write-file path={}", request.path());
        return executeWithMcpGuarantee(
                "write",
                request.path(),
                promptFactory.writePrompt(request.path(), request.task(), request.content())
        );
    }

    private FilesystemTaskResponse executeWithMcpGuarantee(String operation, String path, String userPrompt) {
        McpToolExecutionTracker.reset();
        try {
            ChatResponse chatResponse = chatClient.prompt()
                    .system(promptFactory.systemPrompt())
                    .user(userPrompt)
                    .call()
                    .chatResponse();

            AssistantMessage assistantMessage = chatResponse != null && chatResponse.getResult() != null
                    ? chatResponse.getResult().getOutput()
                    : null;
            String answer = assistantMessage == null ? "" : assistantMessage.getText();

            LOGGER.info(
                    "Filesystem final message: operation={}, hasToolCalls={}, toolCallCount={}, textChars={}",
                    operation,
                    chatResponse != null && chatResponse.hasToolCalls(),
                    assistantMessage == null ? 0 : assistantMessage.getToolCalls().size(),
                    answer == null ? 0 : answer.length()
            );

            int toolAttempts = McpToolExecutionTracker.attemptCount();
            int successfulToolCalls = McpToolExecutionTracker.successCount();
            int failedToolCalls = McpToolExecutionTracker.errorCount();
            LOGGER.info(
                    "Filesystem MCP execution stats for operation={}: attempts={}, successful={}, failed={}",
                    operation,
                    toolAttempts,
                    successfulToolCalls,
                    failedToolCalls
            );
            if (successfulToolCalls == 0) {
                throw new IllegalStateException(
                        "Filesystem agent returned without successful MCP tool execution for operation: "
                                + operation
                );
            }

            if (assistantMessage != null && !assistantMessage.getToolCalls().isEmpty()) {
                String toolCalls = assistantMessage.getToolCalls()
                        .stream()
                        .map(call -> call.name() + "(" + call.arguments() + ")")
                        .collect(Collectors.joining(", "));
                LOGGER.info("Filesystem final message toolCalls: {}", toolCalls);
            }

            return new FilesystemTaskResponse(
                    operation,
                    path,
                    answer == null ? "" : answer.trim(),
                    Instant.now()
            );
        }
        finally {
            McpToolExecutionTracker.clear();
        }
    }
}
