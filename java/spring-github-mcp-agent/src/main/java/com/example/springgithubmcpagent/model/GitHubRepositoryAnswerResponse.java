package com.example.springgithubmcpagent.model;

import java.time.Instant;
import java.util.Objects;

/**
 * HTTP response payload returned after answering a repository question.
 *
 * @param repository normalized repository in `owner/name` format
 * @param question original question submitted by the client
 * @param answer model answer generated with GitHub MCP assistance
 * @param generatedAt timestamp when the answer was produced
 */
public record GitHubRepositoryAnswerResponse(
        String repository,
        String question,
        String answer,
        Instant generatedAt
) {

    /**
     * Validates the response payload before it leaves the business layer.
     */
    public GitHubRepositoryAnswerResponse {
        repository = requireText(repository, "repository");
        question = requireText(question, "question");
        answer = requireText(answer, "answer");
        generatedAt = Objects.requireNonNull(generatedAt, "generatedAt");
    }

    private static String requireText(String value, String fieldName) {
        Objects.requireNonNull(value, fieldName);
        String trimmed = value.trim();
        if (trimmed.isEmpty()) {
            throw new IllegalArgumentException(fieldName + " must not be blank");
        }
        return trimmed;
    }
}
