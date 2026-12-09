package com.example.springgithubmcpagent;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * Entry point for the Spring Boot GitHub MCP agent application.
 */
@SpringBootApplication
public class SpringGithubMcpAgentApplication {

    /**
     * Starts the Spring Boot application that combines Ollama, Spring AI, and the GitHub MCP
     * client into a repository-aware HTTP service.
     *
     * @param args standard Spring Boot command-line arguments
     */
    public static void main(String[] args) {
        SpringApplication.run(SpringGithubMcpAgentApplication.class, args);
    }
}
