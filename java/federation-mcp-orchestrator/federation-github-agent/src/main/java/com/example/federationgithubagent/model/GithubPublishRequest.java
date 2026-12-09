package com.example.federationgithubagent.model;

import jakarta.validation.constraints.NotBlank;

public record GithubPublishRequest(
        @NotBlank String repository,
        @NotBlank String branch,
        @NotBlank String path,
        @NotBlank String content,
        @NotBlank String task
) {
}
