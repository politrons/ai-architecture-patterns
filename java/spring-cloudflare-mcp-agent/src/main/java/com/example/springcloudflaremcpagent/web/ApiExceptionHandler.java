package com.example.springcloudflaremcpagent.web;

import jakarta.validation.ConstraintViolationException;
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.time.Instant;

/**
 * Converts common request and AI-runtime failures into concise JSON responses.
 */
@RestControllerAdvice
public class ApiExceptionHandler {

    /**
     * Handles invalid request payloads and argument parsing failures.
     *
     * @param exception exception thrown while validating or parsing request input
     * @return structured bad-request response
     */
    @ExceptionHandler({
            IllegalArgumentException.class,
            MethodArgumentNotValidException.class,
            ConstraintViolationException.class
    })
    public ResponseEntity<ApiErrorResponse> handleBadRequest(Exception exception) {
        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                .body(new ApiErrorResponse(
                        "bad_request",
                        resolveMessage(exception),
                        Instant.now()
                ));
    }

    /**
     * Handles temporary AI runtime failures such as an unavailable Ollama instance.
     *
     * @param exception transient AI exception raised by Spring AI
     * @return structured service-unavailable response
     */
    @ExceptionHandler(TransientAiException.class)
    public ResponseEntity<ApiErrorResponse> handleTransientAiFailure(TransientAiException exception) {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(new ApiErrorResponse(
                        "ai_runtime_unavailable",
                        "Ollama could not complete the request. Check that the configured model is installed and stable, then try again. Root cause: "
                                + resolveMessage(exception),
                        Instant.now()
                ));
    }

    /**
     * Handles non-transient AI errors such as model/tool incompatibilities returned by Ollama.
     *
     * @param exception non-transient AI exception raised by Spring AI
     * @return structured response with a model-compatibility hint
     */
    @ExceptionHandler(NonTransientAiException.class)
    public ResponseEntity<ApiErrorResponse> handleNonTransientAiFailure(NonTransientAiException exception) {
        String message = resolveMessage(exception);
        if (message.toLowerCase().contains("does not support tools")) {
            return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                    .body(new ApiErrorResponse(
                            "model_does_not_support_tools",
                            "The configured Ollama model cannot use tool-calling. Use a tool-capable model for MCP workflows (for example qwen3-coder:30b, gemma4:31b, or llama3.1:8b). Root cause: "
                                    + message,
                            Instant.now()
                    ));
        }

        return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body(new ApiErrorResponse(
                        "ai_runtime_non_transient_failure",
                        message,
                        Instant.now()
                ));
    }

    /**
     * Handles MCP tool invocation failures and surfaces the tool error as a concise API payload.
     *
     * @param exception tool execution exception raised by Spring AI tool-calling manager
     * @return structured bad-gateway response with MCP tool failure details
     */
    @ExceptionHandler(ToolExecutionException.class)
    public ResponseEntity<ApiErrorResponse> handleToolExecutionFailure(ToolExecutionException exception) {
        return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body(new ApiErrorResponse(
                        "mcp_tool_execution_failed",
                        resolveMessage(exception),
                        Instant.now()
                ));
    }

    private String resolveMessage(Exception exception) {
        if (exception instanceof MethodArgumentNotValidException methodArgumentNotValidException
                && methodArgumentNotValidException.getBindingResult().getFieldError() != null) {
            return methodArgumentNotValidException.getBindingResult().getFieldError().getField()
                    + ": "
                    + methodArgumentNotValidException.getBindingResult().getFieldError().getDefaultMessage();
        }

        return exception.getMessage() == null || exception.getMessage().isBlank()
                ? "The request could not be processed."
                : exception.getMessage();
    }
}
