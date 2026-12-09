package com.example.federationorchestratoragent.model;

import java.time.Instant;

public record FederationExecutionResponse(
        String prompt,
        String repository,
        String branch,
        String outputPath,
        String localOutputPath,
        FederationPlan plan,
        String browserAnswer,
        String filesystemCreateAnswer,
        String filesystemWriteAnswer,
        String githubPublishAnswer,
        Instant generatedAt
) {
}
