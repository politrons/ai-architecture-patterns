package com.example.springcloudflaremcpagent.config;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

import java.util.concurrent.atomic.AtomicReference;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class CloudflareBearerTokenRequestCustomizerTest {

    @Test
    void shouldAddBearerTokenHeaderToCloudflareApiRequests() {
        CloudflareBearerTokenRequestCustomizer customizer =
                new CloudflareBearerTokenRequestCustomizer("cf-test-token");

        AtomicReference<String> authorizationHeader = new AtomicReference<>();
        ExchangeFunction exchangeFunction = request -> {
            authorizationHeader.set(request.headers().getFirst("Authorization"));
            return Mono.just(ClientResponse.create(HttpStatus.OK).build());
        };

        WebClient.Builder builder = WebClient.builder().exchangeFunction(exchangeFunction);
        customizer.customize(builder);

        builder.build()
                .get()
                .uri("https://mcp.cloudflare.com/mcp")
                .retrieve()
                .toBodilessEntity()
                .block();

        assertThat(authorizationHeader.get()).isEqualTo("Bearer cf-test-token");
    }

    @Test
    void shouldNotAddBearerTokenHeaderToPublicDocsRequests() {
        CloudflareBearerTokenRequestCustomizer customizer =
                new CloudflareBearerTokenRequestCustomizer("cf-test-token");

        AtomicReference<String> authorizationHeader = new AtomicReference<>();
        ExchangeFunction exchangeFunction = request -> {
            authorizationHeader.set(request.headers().getFirst("Authorization"));
            return Mono.just(ClientResponse.create(HttpStatus.OK).build());
        };

        WebClient.Builder builder = WebClient.builder().exchangeFunction(exchangeFunction);
        customizer.customize(builder);

        builder.build()
                .get()
                .uri("https://docs.mcp.cloudflare.com/mcp")
                .retrieve()
                .toBodilessEntity()
                .block();

        assertThat(authorizationHeader.get()).isNull();
    }

    @Test
    void shouldRejectBlankToken() {
        assertThatThrownBy(() -> new CloudflareBearerTokenRequestCustomizer("   "))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("must not be blank");
    }
}
