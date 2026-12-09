package com.example.springcloudflaremcpagent.config;

import org.springframework.boot.webclient.WebClientCustomizer;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.WebClient;

import java.util.Objects;

/**
 * Adds the Cloudflare bearer token to requests sent to the authenticated Cloudflare API MCP
 * endpoint. The documentation MCP server is public and does not need this header.
 */
public final class CloudflareBearerTokenRequestCustomizer implements WebClientCustomizer {

    static final String CLOUDFLARE_API_MCP_HOST = "mcp.cloudflare.com";

    private final String apiToken;

    /**
     * Creates the customizer that injects a bearer token into Cloudflare API MCP requests.
     *
     * @param apiToken Cloudflare API token used for MCP authentication
     */
    public CloudflareBearerTokenRequestCustomizer(String apiToken) {
        Objects.requireNonNull(apiToken, "apiToken");
        String trimmed = apiToken.trim();
        if (trimmed.isEmpty()) {
            throw new IllegalArgumentException("apiToken must not be blank");
        }
        this.apiToken = trimmed;
    }

    /**
     * Registers a WebClient filter that adds the bearer token only when the request targets the
     * authenticated Cloudflare API MCP host.
     *
     * @param webClientBuilder Spring Boot WebClient builder used by the MCP WebFlux transport
     */
    @Override
    public void customize(WebClient.Builder webClientBuilder) {
        webClientBuilder.filter((request, next) -> {
            if (!CLOUDFLARE_API_MCP_HOST.equalsIgnoreCase(request.url().getHost())) {
                return next.exchange(request);
            }

            ClientRequest authorizedRequest = ClientRequest.from(request)
                    .headers(headers -> headers.setBearerAuth(apiToken))
                    .build();
            return next.exchange(authorizedRequest);
        });
    }
}
