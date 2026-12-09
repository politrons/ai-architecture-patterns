package com.example.federationorchestratoragent.web;

import java.time.Instant;

public record ApiErrorResponse(String error, String message, Instant timestamp) {
}
