package com.example.springcloudflaremcpagent.web;

import com.example.springcloudflaremcpagent.business.CloudflareAssistantService;
import com.example.springcloudflaremcpagent.model.CloudflareAnswerResponse;
import com.example.springcloudflaremcpagent.model.CloudflareQuestionRequest;
import jakarta.validation.Valid;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Objects;

/**
 * Small HTTP API for asking Cloudflare questions that are answered through Cloudflare MCP tools.
 */
@RestController
@RequestMapping("/api/cloudflare")
public class CloudflareAssistantController {

    private final CloudflareAssistantService assistantService;

    /**
     * Creates the controller that exposes the Cloudflare-question workflow over HTTP.
     *
     * @param assistantService service that executes the Cloudflare MCP workflow
     */
    public CloudflareAssistantController(CloudflareAssistantService assistantService) {
        this.assistantService = Objects.requireNonNull(assistantService, "assistantService");
    }

    /**
     * Answers a Cloudflare question by delegating to the Cloudflare MCP assistant service.
     *
     * @param request validated Cloudflare question payload
     * @return generated answer and metadata about the request
     */
    @PostMapping("/ask")
    public CloudflareAnswerResponse ask(@Valid @RequestBody CloudflareQuestionRequest request) {
        return assistantService.answer(request);
    }

    /**
     * Answers a Cloudflare question and returns only the generated answer as plain text. This is
     * convenient for terminal usage with `curl`, because line breaks are rendered directly instead
     * of being escaped inside a JSON string.
     *
     * @param request validated Cloudflare question payload
     * @return plain-text assistant answer with terminal-friendly line breaks
     */
    @PostMapping(path = "/ask-text", produces = MediaType.TEXT_PLAIN_VALUE)
    public String askText(@Valid @RequestBody CloudflareQuestionRequest request) {
        return assistantService.answer(request).answer();
    }
}
