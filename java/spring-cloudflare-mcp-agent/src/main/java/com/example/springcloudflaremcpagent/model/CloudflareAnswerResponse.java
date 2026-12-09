package com.example.springcloudflaremcpagent.model;

import java.time.Instant;
import java.util.Objects;

/**
 * HTTP response payload returned after answering a Cloudflare question.
 *
 * @param scope original Cloudflare scope submitted by the client
 * @param question original question submitted by the client
 * @param answer model answer generated with Cloudflare MCP assistance
 * @param generatedAt timestamp when the answer was produced
 */
public record CloudflareAnswerResponse(
        String scope,
        String question,
        String answer,
        Instant generatedAt
) {

    /**
     * Validates the response payload before it leaves the business layer.
     */
    public CloudflareAnswerResponse {
        scope = requireText(scope, "scope");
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
