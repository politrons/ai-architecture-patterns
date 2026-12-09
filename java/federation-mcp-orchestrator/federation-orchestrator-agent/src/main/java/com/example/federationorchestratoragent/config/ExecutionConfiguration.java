package com.example.federationorchestratoragent.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

@Configuration
public class ExecutionConfiguration {

    @Bean(destroyMethod = "shutdown")
    public ExecutorService federationExecutor() {
        return Executors.newFixedThreadPool(4);
    }
}
