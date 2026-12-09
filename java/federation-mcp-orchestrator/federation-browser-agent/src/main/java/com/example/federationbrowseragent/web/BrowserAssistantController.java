package com.example.federationbrowseragent.web;

import com.example.federationbrowseragent.business.BrowserAssistantService;
import com.example.federationbrowseragent.model.BrowserTaskRequest;
import com.example.federationbrowseragent.model.BrowserTaskResponse;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/browser")
public class BrowserAssistantController {

    private final BrowserAssistantService assistantService;

    public BrowserAssistantController(BrowserAssistantService assistantService) {
        this.assistantService = assistantService;
    }

    @PostMapping("/research")
    public BrowserTaskResponse research(@Valid @RequestBody BrowserTaskRequest request) {
        return assistantService.execute(request);
    }
}
