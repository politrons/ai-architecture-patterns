package com.example.springgithubmcpagent.business;

import com.example.springgithubmcpagent.util.RepositoryCoordinates;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class GitHubPromptFactoryTest {

    private final GitHubPromptFactory promptFactory = new GitHubPromptFactory();

    @Test
    void shouldBuildRepositoryScopedUserPrompt() {
        RepositoryCoordinates repository = RepositoryCoordinates.parse("spring-projects/spring-ai");

        String prompt = promptFactory.userPrompt(
                repository,
                "Which open issues look highest priority?"
        );

        assertThat(prompt).contains("Repository: spring-projects/spring-ai");
        assertThat(prompt).contains("Which open issues look highest priority?");
        assertThat(prompt).contains("Inspect live GitHub data through MCP tools");
    }

    @Test
    void shouldDescribeGitHubMcpRulesInSystemPrompt() {
        String prompt = promptFactory.systemPrompt();

        assertThat(prompt).contains("GitHub's official MCP server");
        assertThat(prompt).contains("Do not invent issues");
        assertThat(prompt).contains("Evidence");
    }
}
