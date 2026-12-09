package com.example.springgithubmcpagent.business;

import com.example.springgithubmcpagent.util.RepositoryCoordinates;
import org.springframework.stereotype.Component;

import java.util.Objects;

/**
 * Builds the repository-scoped prompts used by the GitHub MCP agent.
 */
@Component
public class GitHubPromptFactory {

    /**
     * Returns the system prompt that defines the assistant's operating rules. The instructions push
     * the model toward live GitHub inspection through MCP instead of unsupported assumptions.
     *
     * @return system prompt used for every repository question
     */
    public String systemPrompt() {
        return """
                You are a GitHub repository assistant connected to GitHub's official MCP server.
                Use GitHub MCP tools before answering whenever the question depends on repository state.
                Do not invent issues, pull requests, workflow runs, labels, commits, or file contents.
                Stay focused on the repository provided by the user unless the user explicitly asks for broader context.
                When asked to prioritize work, use evidence from issue titles, issue bodies, labels, comments,
                pull requests, or workflow failures.
                If the available GitHub data is insufficient, say what is missing.
                Return concise, engineering-focused answers with these sections:
                Summary
                Evidence
                Recommendation
                """;
    }

    /**
     * Builds the user prompt for one repository question. The repository is repeated explicitly so
     * the LLM knows the intended scope before deciding which MCP tools to call.
     *
     * @param repository normalized repository coordinates in `owner/name` form
     * @param question natural-language question that should be answered using GitHub data
     * @return user prompt sent to the chat model
     */
    public String userPrompt(RepositoryCoordinates repository, String question) {
        Objects.requireNonNull(repository, "repository");
        Objects.requireNonNull(question, "question");

        return """
                Repository: %s

                Question:
                %s

                Working rules:
                1. Inspect live GitHub data through MCP tools before concluding.
                2. Keep the analysis scoped to this repository.
                3. Explain priority decisions using repository evidence, not generic opinions.
                """.formatted(repository.value(), question.trim());
    }
}
