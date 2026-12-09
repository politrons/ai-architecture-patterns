package com.example.springgithubmcpagent.web;

import jakarta.validation.ConstraintViolationException;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.time.Instant;

/**
 * Converts common input failures into concise `400 Bad Request` JSON responses.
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
     * Handles temporary AI runtime failures such as an unavailable Ollama instance or a model
     * runner crash.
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
