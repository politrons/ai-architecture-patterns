package com.example.federationorchestratoragent.model;

import jakarta.validation.constraints.NotBlank;

public record FederationExecutionRequest(
        @NotBlank String prompt,
        @NotBlank String repository,
        String branch,
        String outputPath
) {
}
