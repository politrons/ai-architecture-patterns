package com.example.springgithubmcpagent.web;

import com.example.springgithubmcpagent.business.GitHubRepositoryAssistantService;
import com.example.springgithubmcpagent.model.GitHubRepositoryAnswerResponse;
import com.example.springgithubmcpagent.model.GitHubRepositoryQuestionRequest;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Objects;

/**
 * Small HTTP API for asking repository questions that are answered through GitHub MCP tools.
 */
@RestController
@RequestMapping("/api/github")
public class GitHubAssistantController {

    private final GitHubRepositoryAssistantService assistantService;

    /**
     * Creates the controller that exposes the repository-question workflow over HTTP.
     *
     * @param assistantService service that executes the GitHub MCP workflow
     */
    public GitHubAssistantController(GitHubRepositoryAssistantService assistantService) {
        this.assistantService = Objects.requireNonNull(assistantService, "assistantService");
    }

    /**
     * Answers a repository question by delegating to the GitHub MCP assistant service.
     *
     * @param request validated repository question payload
     * @return generated answer and metadata about the request
     */
    @PostMapping("/ask")
    public GitHubRepositoryAnswerResponse ask(@Valid @RequestBody GitHubRepositoryQuestionRequest request) {
        return assistantService.answer(request);
    }
}
