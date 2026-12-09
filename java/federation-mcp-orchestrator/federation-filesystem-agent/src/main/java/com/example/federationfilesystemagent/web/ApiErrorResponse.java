package com.example.federationfilesystemagent.web;

import java.time.Instant;

public record ApiErrorResponse(String error, String message, Instant timestamp) {
}
