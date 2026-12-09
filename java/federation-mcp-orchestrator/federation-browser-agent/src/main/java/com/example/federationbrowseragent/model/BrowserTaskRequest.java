package com.example.federationbrowseragent.model;

import jakarta.validation.constraints.NotBlank;

public record BrowserTaskRequest(@NotBlank String task) {
}
