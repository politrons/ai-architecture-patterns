package com.example.springcloudflaremcpagent.web;

import java.time.Instant;
import java.util.Objects;

/**
 * Small JSON error payload returned when request validation or runtime failures occur.
 *
 * @param error machine-friendly error code
 * @param message human-readable explanation of the failure
 * @param timestamp time when the error was generated
 */
public record ApiErrorResponse(String error, String message, Instant timestamp) {

    /**
     * Validates the error payload before it is returned to the caller.
     */
    public ApiErrorResponse {
        error = requireText(error, "error");
        message = requireText(message, "message");
        timestamp = Objects.requireNonNull(timestamp, "timestamp");
    }

    private static String requireText(String value, String fieldName) {
        Objects.requireNonNull(value, fieldName);
        String trimmed = value.trim();
        if (trimmed.isEmpty()) {
            throw new IllegalArgumentException(fieldName + " must not be blank");
        }
        return trimmed;
    }
}
