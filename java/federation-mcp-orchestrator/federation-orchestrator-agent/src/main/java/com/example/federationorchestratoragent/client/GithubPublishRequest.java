package com.example.federationorchestratoragent.client;

public record GithubPublishRequest(String repository, String branch, String path, String content, String task) {
}
