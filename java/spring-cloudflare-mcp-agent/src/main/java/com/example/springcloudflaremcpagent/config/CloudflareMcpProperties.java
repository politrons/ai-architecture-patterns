package com.example.springcloudflaremcpagent.config;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Cloudflare-specific properties needed by the remote MCP connections.
 *
 * @param apiToken bearer token sent to Cloudflare MCP servers
 */
@Validated
@ConfigurationProperties(prefix = "cloudflare.mcp")
public record CloudflareMcpProperties(@NotBlank String apiToken) {
}
