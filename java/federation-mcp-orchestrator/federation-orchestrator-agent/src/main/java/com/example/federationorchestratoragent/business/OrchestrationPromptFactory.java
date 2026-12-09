package com.example.federationorchestratoragent.business;

import org.springframework.stereotype.Component;

@Component
public class OrchestrationPromptFactory {

    public String systemPrompt() {
        return """
                You are the Federation Orchestrator in a multi-agent architecture.
                You do not execute tools directly.
                Your job is to break one user prompt into 3 worker tasks:
                - browser task
                - filesystem task
                - github task

                Return only strict JSON with this schema:
                {
                  "browserTask": "...",
                  "filesystemTask": "...",
                  "githubTask": "...",
                  "outputPath": "..."
                }

                Rules:
                - No markdown.
                - No extra keys.
                - Use concise executable tasks.
                - outputPath must be a Java file path.
                - Never include implementation/code in any task.
                - Never return Java source code yourself.
                - Your only responsibility is decomposition and delegation.
                """;
    }

    public String userPrompt(String prompt, String repository, String branch, String outputPath) {
        return """
                User goal: %s
                Repository: %s
                Branch: %s
                Preferred output path: %s
                """.formatted(prompt, repository, branch, outputPath);
    }
}
