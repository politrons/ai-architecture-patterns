package com.example.springcloudflaremcpagent.web;

import org.junit.jupiter.api.Test;
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.http.HttpStatus;

import static org.assertj.core.api.Assertions.assertThat;

class ApiExceptionHandlerTest {

    private final ApiExceptionHandler handler = new ApiExceptionHandler();

    @Test
    void shouldReturnBadRequestWhenModelDoesNotSupportTools() {
        NonTransientAiException exception =
                new NonTransientAiException("HTTP 400 - model does not support tools");

        var response = handler.handleNonTransientAiFailure(exception);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().error()).isEqualTo("model_does_not_support_tools");
        assertThat(response.getBody().message()).contains("cannot use tool-calling");
    }

    @Test
    void shouldReturnBadGatewayForOtherNonTransientFailures() {
        NonTransientAiException exception =
                new NonTransientAiException("HTTP 500 - upstream failed");

        var response = handler.handleNonTransientAiFailure(exception);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_GATEWAY);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().error()).isEqualTo("ai_runtime_non_transient_failure");
        assertThat(response.getBody().message()).contains("upstream failed");
    }

    @Test
    void shouldReturnBadGatewayWhenMcpToolExecutionFails() {
        ToolDefinition definition = ToolDefinition.builder()
                .name("execute")
                .description("Cloudflare execute tool")
                .inputSchema("{}")
                .build();
        ToolExecutionException exception = new ToolExecutionException(
                definition,
                new IllegalStateException("Cloudflare API error: 7003 invalid route")
        );

        var response = handler.handleToolExecutionFailure(exception);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_GATEWAY);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().error()).isEqualTo("mcp_tool_execution_failed");
        assertThat(response.getBody().message()).contains("Cloudflare API error: 7003");
    }
}
