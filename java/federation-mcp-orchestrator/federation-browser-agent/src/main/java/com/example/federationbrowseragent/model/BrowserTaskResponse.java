package com.example.federationbrowseragent.model;

import java.time.Instant;

public record BrowserTaskResponse(String task, String answer, Instant generatedAt) {
}
