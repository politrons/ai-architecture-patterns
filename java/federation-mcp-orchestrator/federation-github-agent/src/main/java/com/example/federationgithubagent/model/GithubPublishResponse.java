package com.example.federationgithubagent.model;

import java.time.Instant;

public record GithubPublishResponse(
        String repository,
        String branch,
        String path,
        String answer,
        Instant generatedAt
) {
}
