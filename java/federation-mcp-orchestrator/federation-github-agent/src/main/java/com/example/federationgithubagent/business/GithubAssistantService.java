package com.example.federationgithubagent.business;

import com.example.federationgithubagent.model.GithubPublishRequest;
import com.example.federationgithubagent.model.GithubPublishResponse;
import com.example.federationgithubagent.util.RepositoryCoordinates;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.Collectors;

@Service
public class GithubAssistantService {

    private static final Logger LOGGER = LoggerFactory.getLogger(GithubAssistantService.class);
    private static final String PUBLISH_TOOL_NAME = "create_or_update_file";

    private final ChatClient chatClient;
    private final GithubPromptFactory promptFactory;

    public GithubAssistantService(ChatClient chatClient, GithubPromptFactory promptFactory) {
        this.chatClient = Objects.requireNonNull(chatClient, "chatClient");
        this.promptFactory = Objects.requireNonNull(promptFactory, "promptFactory");
    }

    public GithubPublishResponse publish(GithubPublishRequest request) {
        Objects.requireNonNull(request, "request");

        RepositoryCoordinates repository = RepositoryCoordinates.parse(request.repository());

        LOGGER.info("GitHub agent publishing file '{}' into '{}' branch '{}'.", request.path(), repository.value(), request.branch());

        McpToolExecutionTracker.reset();
        try {
            ChatResponse chatResponse = chatClient.prompt()
                    .system(promptFactory.systemPrompt())
                    .user(promptFactory.userPrompt(
                            repository,
                            request.branch(),
                            request.path(),
                            request.content(),
                            request.task()
                    ))
                    .call()
                    .chatResponse();

            AssistantMessage assistantMessage = chatResponse != null && chatResponse.getResult() != null
                    ? chatResponse.getResult().getOutput()
                    : null;
            String answer = assistantMessage == null ? "" : assistantMessage.getText();
            String normalizedAnswer = answer == null ? "" : answer.trim();

            LOGGER.info(
                    "GitHub final message: hasToolCalls={}, toolCallCount={}, textChars={}",
                    chatResponse != null && chatResponse.hasToolCalls(),
                    assistantMessage == null ? 0 : assistantMessage.getToolCalls().size(),
                    answer == null ? 0 : answer.length()
            );

            int toolAttempts = McpToolExecutionTracker.attemptCount();
            int successfulToolCalls = McpToolExecutionTracker.successCount();
            int failedToolCalls = McpToolExecutionTracker.errorCount();
            String lastToolError = McpToolExecutionTracker.lastErrorMessage();
            List<McpToolExecutionTracker.ToolEvent> toolEvents = McpToolExecutionTracker.events();
            boolean publishAttempted = toolEvents.stream()
                    .anyMatch(event -> PUBLISH_TOOL_NAME.equals(event.toolName()));
            boolean publishSucceeded = toolEvents.stream()
                    .anyMatch(event -> PUBLISH_TOOL_NAME.equals(event.toolName()) && event.success());
            LOGGER.info(
                    "GitHub MCP execution stats: attempts={}, successful={}, failed={}, publishAttempted={}, publishSucceeded={}, lastError={}",
                    toolAttempts,
                    successfulToolCalls,
                    failedToolCalls,
                    publishAttempted,
                    publishSucceeded,
                    lastToolError == null || lastToolError.isBlank() ? "<none>" : lastToolError
            );
            if (toolAttempts == 0) {
                throw new IllegalStateException("GitHub agent returned without MCP tool execution.");
            }

            if (!publishSucceeded) {
                Optional<McpToolExecutionTracker.ToolEvent> publishFailure = findLatestPublishFailure(toolEvents);
                if (publishFailure.isPresent() && isPermissionDenied(publishFailure.get().toolOutput())) {
                    throw new IllegalStateException(
                            "GitHub publish failed: 403 Resource not accessible by personal access token. "
                                    + "Use a PAT with repository write permissions (classic: repo; fine-grained: "
                                    + "Contents Read and Write for repository '" + repository.value() + "')."
                    );
                }

                String publishFailureSummary = publishFailure
                        .map(McpToolExecutionTracker.ToolEvent::toolOutput)
                        .orElse(lastToolError == null ? "<none>" : lastToolError);
                throw new IllegalStateException(
                        "GitHub publish did not complete. Tool '" + PUBLISH_TOOL_NAME + "' was not successful. "
                                + "lastPublishFailure=" + publishFailureSummary
                );
            }

            if (assistantMessage != null && !assistantMessage.getToolCalls().isEmpty()) {
                String toolCalls = assistantMessage.getToolCalls()
                        .stream()
                        .map(call -> call.name() + "(" + call.arguments() + ")")
                        .collect(Collectors.joining(", "));
                LOGGER.info("GitHub final message toolCalls: {}", toolCalls);
            }

            if (normalizedAnswer.isBlank()) {
                normalizedAnswer = """
                        Publish completed successfully via MCP tool create_or_update_file.
                        Repository: %s
                        Branch: %s
                        Path: %s
                        """.formatted(repository.value(), request.branch(), request.path()).trim();
                LOGGER.warn(
                        "GitHub final message was empty after successful publish; using deterministic fallback summary."
                );
            }

            return new GithubPublishResponse(
                    repository.value(),
                    request.branch(),
                    request.path(),
                    normalizedAnswer,
                    Instant.now()
            );
        }
        finally {
            McpToolExecutionTracker.clear();
        }
    }

    private static Optional<McpToolExecutionTracker.ToolEvent> findLatestPublishFailure(
            List<McpToolExecutionTracker.ToolEvent> events
    ) {
        for (int i = events.size() - 1; i >= 0; i--) {
            McpToolExecutionTracker.ToolEvent event = events.get(i);
            if (PUBLISH_TOOL_NAME.equals(event.toolName()) && !event.success()) {
                return Optional.of(event);
            }
        }
        return Optional.empty();
    }

    private static boolean isPermissionDenied(String errorMessage) {
        if (errorMessage == null) {
            return false;
        }
        String normalized = errorMessage.toLowerCase();
        return normalized.contains("403")
                && normalized.contains("resource not accessible by personal access token");
    }
}
