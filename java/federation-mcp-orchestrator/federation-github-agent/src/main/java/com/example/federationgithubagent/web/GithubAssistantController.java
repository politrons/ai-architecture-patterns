package com.example.federationgithubagent.web;

import com.example.federationgithubagent.business.GithubAssistantService;
import com.example.federationgithubagent.model.GithubPublishRequest;
import com.example.federationgithubagent.model.GithubPublishResponse;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/github")
public class GithubAssistantController {

    private final GithubAssistantService assistantService;

    public GithubAssistantController(GithubAssistantService assistantService) {
        this.assistantService = assistantService;
    }

    @PostMapping("/publish")
    public GithubPublishResponse publish(@Valid @RequestBody GithubPublishRequest request) {
        return assistantService.publish(request);
    }
}
