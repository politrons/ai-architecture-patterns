package com.example.federationgithubagent.business;

import com.example.federationgithubagent.util.RepositoryCoordinates;
import org.springframework.stereotype.Component;

@Component
public class GithubPromptFactory {

    public String systemPrompt() {
        return """
                You are the GitHub Worker in a federated MCP architecture.
                You must use GitHub MCP tools to publish files.
                Do not invent repository state.
                Use MCP tools to create/update the requested path in the target branch.
                Return a concise report with repository, branch, path and resulting commit/reference.
                """;
    }

    public String userPrompt(RepositoryCoordinates repository, String branch, String path, String content, String task) {
        return """
                Task: %s
                Repository: %s
                Branch: %s
                Path: %s

                File content to publish:
                %s
                """.formatted(task, repository.value(), branch, path, content);
    }
}
