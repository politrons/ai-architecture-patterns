package com.example.federationfilesystemagent.model;

import java.time.Instant;

public record FilesystemTaskResponse(String operation, String path, String answer, Instant generatedAt) {
}
