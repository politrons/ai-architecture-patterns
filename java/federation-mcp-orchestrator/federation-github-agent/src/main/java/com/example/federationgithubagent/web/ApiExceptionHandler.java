package com.example.federationgithubagent.web;

import jakarta.validation.ConstraintViolationException;
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.time.Instant;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler({
            IllegalArgumentException.class,
            MethodArgumentNotValidException.class,
            ConstraintViolationException.class
    })
    public ResponseEntity<ApiErrorResponse> handleBadRequest(Exception exception) {
        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                .body(new ApiErrorResponse("bad_request", resolveMessage(exception), Instant.now()));
    }

    @ExceptionHandler(IllegalStateException.class)
    public ResponseEntity<ApiErrorResponse> handleInvalidAgentState(IllegalStateException exception) {
        return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body(new ApiErrorResponse("mcp_tool_execution_missing", resolveMessage(exception), Instant.now()));
    }

    @ExceptionHandler(TransientAiException.class)
    public ResponseEntity<ApiErrorResponse> handleTransientAiFailure(TransientAiException exception) {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(new ApiErrorResponse("ai_runtime_unavailable", resolveMessage(exception), Instant.now()));
    }

    @ExceptionHandler(ResourceAccessException.class)
    public ResponseEntity<ApiErrorResponse> handleResourceAccessFailure(ResourceAccessException exception) {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(new ApiErrorResponse("ai_runtime_unavailable", resolveMessage(exception), Instant.now()));
    }

    @ExceptionHandler(NonTransientAiException.class)
    public ResponseEntity<ApiErrorResponse> handleNonTransientAiFailure(NonTransientAiException exception) {
        String message = resolveMessage(exception);
        if (message.toLowerCase().contains("does not support tools")) {
            return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                    .body(new ApiErrorResponse("model_does_not_support_tools", message, Instant.now()));
        }

        return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body(new ApiErrorResponse("ai_runtime_non_transient_failure", message, Instant.now()));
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
