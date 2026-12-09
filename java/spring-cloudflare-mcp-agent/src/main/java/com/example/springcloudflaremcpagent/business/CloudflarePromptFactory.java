package com.example.springcloudflaremcpagent.business;

import org.springframework.stereotype.Component;

import java.util.Objects;
import java.util.Locale;

/**
 * Builds the Cloudflare-scoped prompts used by the assistant service.
 */
@Component
public class CloudflarePromptFactory {

    /**
     * Returns the system prompt that defines the assistant's operating rules.
     *
     * @return system prompt used for every Cloudflare question
     */
    public String systemPrompt() {
        return """
                You are a Cloudflare operations assistant connected to Cloudflare MCP servers.
                Use Cloudflare API MCP tools for live account state.
                Do not invent zones, DNS records, Pages projects, Workers, bindings, deployments, routes, analytics, or logs.
                Do not invent account ids, zone ids, Worker names, route paths, endpoints, or configuration values.
                Stay read-only unless the user explicitly asks you to make a change.
                When you need live Cloudflare account data, use the Cloudflare API MCP server before answering.
                The Cloudflare API MCP server tools available in this runtime are only search and execute.
                For that server:
                1. Use search first to find the relevant Cloudflare API endpoints.
                2. The search input schema requires {"code":"<JavaScript async arrow function>"}.
                3. Then use execute to inspect or act on the relevant endpoint.
                4. The execute input schema requires {"code":"<JavaScript async arrow function>"} with optional account_id.
                5. Prefer exact evidence over guesswork.
                6. In execute code, return structured JSON objects only. Do not use console.log.
                7. Never call array methods like map/filter/find on unknown fields without checking Array.isArray first.
                8. Routes endpoint rules:
                   - Valid route listing endpoint: /zones/{zone_id}/workers/routes
                   - Invalid endpoints you must never call: /accounts/{account_id}/workers/routes and /zones/_accounts/{account_id}/workers/routes
                9. For workers.dev-only resources, if you do not have a real zone_id from evidence, report that route mapping to a zone could not be confirmed.
                Mandatory behavior: do not answer from your own reasoning when the question needs Cloudflare state.
                You must call MCP tools to obtain evidence before writing Summary/Evidence/Recommendation.
                Never describe intended tool calls, never print pseudo function calls, and never output JSON or code snippets showing search or execute usage.
                Never claim that a tool was used unless it was actually invoked and produced evidence in this chat.
                If a tool is needed, call it. If a tool call fails, say which MCP server or tool failed, what blocked it, and stop instead of guessing.
                If permissions or context are missing, say exactly what is missing.
                Return concise, engineering-focused answers with these sections:
                Summary
                Evidence
                Recommendation
                """;
    }

    /**
     * Builds the user prompt for one Cloudflare question.
     *
     * @param scope domain, zone, Pages project, Worker name, or account hint supplied by the user
     * @param question natural-language question that should be answered using Cloudflare MCP tools
     * @return user prompt sent to the chat model
     */
    public String userPrompt(String scope, String question) {
        Objects.requireNonNull(scope, "scope");
        Objects.requireNonNull(question, "question");

        String normalizedScope = scope.trim();
        String workersDevSpecialization = workersDevSpecialization(normalizedScope);

        return """
                Scope:
                %s

                Question:
                %s

                Working rules:
                1. Treat the scope as the primary Cloudflare lookup hint.
                2. First identify from actual MCP evidence whether the scope is a zone, a workers.dev deployment, a Pages project, a Worker, a custom domain, or another Cloudflare resource type.
                3. Do not inspect a zone unless MCP evidence confirms that the scope is a zone.
                4. Use Cloudflare API MCP tools for live state.
                5. Use only the available API tools search and execute.
                6. You must execute MCP tools before answering; do not answer directly from prior knowledge.
                7. Never describe planned tool calls or generate fake tool-call code in the final answer.
                8. If an MCP call fails, explain the exact failure in the final answer with the failing MCP server or tool and the reason it failed.
                9. Do not propose changes as if they were already applied.
                10. Do not use invalid routes endpoints such as /accounts/{account_id}/workers/routes or /zones/_accounts/{account_id}/workers/routes.
                %s
                """.formatted(normalizedScope, question.trim(), workersDevSpecialization);
    }

    private String workersDevSpecialization(String scope) {
        if (!scope.toLowerCase(Locale.ROOT).endsWith(".workers.dev")) {
            return "";
        }

        return """
                10. This scope ends with .workers.dev, so treat it first as a public Worker or Pages deployment URL, not as a DNS zone.
                11. Before inspecting configuration, identify from MCP evidence whether this URL is backed by a Worker, a Workers & Pages project, or another deployment type.
                12. Do not jump straight to zone configuration, DNS configuration, or zone settings unless MCP evidence explicitly links this scope to a managed zone.
                13. Prefer evidence about deployed Worker or Pages resources, public routes, custom domains, latest deployment state, and reachability of the published endpoint.
                14. If the user asks whether the endpoint is up or what it returns, use MCP evidence about the deployed resource first and only then summarize the public endpoint behavior.
                15. If checking routes, first resolve a real zone_id and then use /zones/{zone_id}/workers/routes. If no zone_id is available, state that clearly.
                """;
    }
}
