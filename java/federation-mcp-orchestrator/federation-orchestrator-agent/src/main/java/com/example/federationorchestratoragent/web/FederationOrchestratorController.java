package com.example.federationorchestratoragent.web;

import com.example.federationorchestratoragent.business.FederationOrchestratorService;
import com.example.federationorchestratoragent.model.FederationExecutionRequest;
import com.example.federationorchestratoragent.model.FederationExecutionResponse;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/federation")
public class FederationOrchestratorController {

    private final FederationOrchestratorService orchestratorService;

    public FederationOrchestratorController(FederationOrchestratorService orchestratorService) {
        this.orchestratorService = orchestratorService;
    }

    @PostMapping("/execute")
    public FederationExecutionResponse execute(@Valid @RequestBody FederationExecutionRequest request) {
        return orchestratorService.execute(request);
    }
}
