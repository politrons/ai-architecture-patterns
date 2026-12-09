package com.example.springgithubmcpagent.business;

import com.example.springgithubmcpagent.model.GitHubRepositoryAnswerResponse;
import com.example.springgithubmcpagent.model.GitHubRepositoryQuestionRequest;
import com.example.springgithubmcpagent.util.RepositoryCoordinates;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.Objects;

/**
 * Main business workflow for answering repository questions through Ollama plus GitHub MCP tools.
 *
 * Spring wires the {@link ChatClient} injected into this service in two layers:
 *
 * 1. Spring AI reads the DSL-style configuration in `application.yml`, especially:
 *    - `spring.ai.model.chat=ollama`
 *    - `spring.ai.ollama.*`
 *    - `spring.ai.mcp.client.*`
 *
 * 2. From that configuration, Spring Boot auto-configures the lower-level infrastructure:
 *    - the Ollama chat model used as the LLM backend
 *    - the MCP client connections used to discover GitHub tools
 *    - a {@link ChatClient.Builder} bean
 *
 * 3. Our custom configuration in
 *    `com.example.springgithubmcpagent.config.ChatClientConfiguration`
 *    receives that auto-configured {@link ChatClient.Builder}, attaches the MCP tool callbacks,
 *    and finally builds the {@link ChatClient} bean that this service consumes.
 *
 * So the YAML does not instantiate {@link ChatClient} directly by itself. The YAML drives Spring
 * AI auto-configuration, and that auto-configuration provides the builder and model/runtime pieces
 * that our configuration class turns into the final {@link ChatClient}.
 */
@Service
public class GitHubRepositoryAssistantService {

    private static final Logger LOGGER = LoggerFactory.getLogger(GitHubRepositoryAssistantService.class);

    private final ChatClient chatClient;
    private final GitHubPromptFactory promptFactory;

    /**
     * Creates the service that coordinates prompt creation and model execution.
     * The injected {@link ChatClient} is the shared bean built in
     * `ChatClientConfiguration.githubChatClient(...)` from the auto-configured Spring AI builder.
     *
     * @param chatClient Spring AI chat client already configured with GitHub MCP tool callbacks
     * @param promptFactory prompt builder that scopes each request to a specific repository
     */
    public GitHubRepositoryAssistantService(ChatClient chatClient, GitHubPromptFactory promptFactory) {
        this.chatClient = Objects.requireNonNull(chatClient, "chatClient");
        this.promptFactory = Objects.requireNonNull(promptFactory, "promptFactory");
    }

    /**
     * Answers a repository question by sending the request to the LLM and allowing the model to
     * call GitHub MCP tools as needed. The method validates the repository format first so the
     * prompt remains precise and easy for readers to reason about.
     *
     * @param request repository and question submitted by the caller
     * @return answer payload containing the original request values and the generated answer
     */
    public GitHubRepositoryAnswerResponse answer(GitHubRepositoryQuestionRequest request) {
        Objects.requireNonNull(request, "request");

        RepositoryCoordinates repository = RepositoryCoordinates.parse(request.repository());
        LOGGER.info("Answering GitHub MCP request for repository '{}' with question '{}'.",
                repository.value(),
                request.question());

        String answer = chatClient.prompt()
                .system(promptFactory.systemPrompt())
                .user(promptFactory.userPrompt(repository, request.question()))
                .call()
                .content();

        LOGGER.info("Completed GitHub MCP request for repository '{}'.", repository.value());
        return new GitHubRepositoryAnswerResponse(
                repository.value(),
                request.question(),
                answer,
                Instant.now()
        );
    }
}
