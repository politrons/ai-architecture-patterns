package com.example.springcloudflaremcpagent;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * Entry point for the Spring Boot Cloudflare MCP agent application.
 */
@SpringBootApplication
public class SpringCloudflareMcpAgentApplication {

    /**
     * Starts the Spring Boot application that combines Ollama, Spring AI, and Cloudflare MCP
     * servers into a Cloudflare-aware HTTP service.
     *
     * @param args standard Spring Boot command-line arguments
     */
    public static void main(String[] args) {
        SpringApplication.run(SpringCloudflareMcpAgentApplication.class, args);
    }
}
