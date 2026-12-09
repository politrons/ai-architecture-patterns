package com.example.federationorchestratoragent.model;

public record FederationPlan(
        String browserTask,
        String filesystemTask,
        String githubTask,
        String outputPath
) {
}
