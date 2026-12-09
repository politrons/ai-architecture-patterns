package com.example.springgithubmcpagent.model;

import jakarta.validation.constraints.NotBlank;

/**
 * HTTP request payload for asking a repository-scoped question.
 *
 * @param repository repository in `owner/name` format
 * @param question natural-language question that should be answered using GitHub MCP tools
 */
public record GitHubRepositoryQuestionRequest(
        @NotBlank String repository,
        @NotBlank String question
) {
}
