package com.example.federationorchestratoragent.client;

public record FilesystemWriteRequest(String path, String task, String content) {
}
