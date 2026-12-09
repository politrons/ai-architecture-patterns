package com.example.springcloudflaremcpagent.business;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class CloudflarePromptFactoryTest {

    private final CloudflarePromptFactory promptFactory = new CloudflarePromptFactory();

    @Test
    void shouldBuildCloudflareScopedUserPrompt() {
        String prompt = promptFactory.userPrompt(
                "my-workers-and-pages-site.example.com",
                "Inspect this site and tell me if anything looks risky."
        );

        assertThat(prompt).contains("Scope:");
        assertThat(prompt).contains("my-workers-and-pages-site.example.com");
        assertThat(prompt).contains("Inspect this site and tell me if anything looks risky.");
        assertThat(prompt).contains("Use Cloudflare API MCP tools for live state.");
    }

    @Test
    void shouldSpecializeWorkersDevScopes() {
        String prompt = promptFactory.userPrompt(
                "broad-fire-52f6.politrons.workers.dev",
                "Tell me whether this hello world deployment is up and what public domains or routes back it."
        );

        assertThat(prompt).contains("This scope ends with .workers.dev");
        assertThat(prompt).contains("public Worker or Pages deployment URL");
        assertThat(prompt).contains("Do not jump straight to zone configuration");
        assertThat(prompt).contains("latest deployment state");
    }

    @Test
    void shouldDescribeCloudflareMcpRulesInSystemPrompt() {
        String prompt = promptFactory.systemPrompt();

        assertThat(prompt).contains("Cloudflare operations assistant");
        assertThat(prompt).contains("tools available in this runtime are only search and execute");
        assertThat(prompt).contains("search input schema requires");
        assertThat(prompt).contains("You must call MCP tools to obtain evidence");
        assertThat(prompt).contains("Valid route listing endpoint: /zones/{zone_id}/workers/routes");
        assertThat(prompt).contains("never call: /accounts/{account_id}/workers/routes");
        assertThat(prompt).contains("Never describe intended tool calls");
        assertThat(prompt).contains("If a tool call fails, say which MCP server or tool failed");
        assertThat(prompt).contains("Summary");
    }
}
