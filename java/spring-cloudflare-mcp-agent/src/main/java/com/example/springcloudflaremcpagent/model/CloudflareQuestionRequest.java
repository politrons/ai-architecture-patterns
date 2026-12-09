package com.example.springcloudflaremcpagent.model;

import jakarta.validation.constraints.NotBlank;

/**
 * HTTP request payload for asking a Cloudflare-scoped question.
 *
 * @param scope domain, zone, Pages project, Worker name, or account-level hint
 * @param question natural-language question that should be answered using Cloudflare MCP tools
 */
public record CloudflareQuestionRequest(
        @NotBlank String scope,
        @NotBlank String question
) {
}
