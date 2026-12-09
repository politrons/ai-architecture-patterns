package com.example.federationgithubagent.web;

import java.time.Instant;

public record ApiErrorResponse(String error, String message, Instant timestamp) {
}
