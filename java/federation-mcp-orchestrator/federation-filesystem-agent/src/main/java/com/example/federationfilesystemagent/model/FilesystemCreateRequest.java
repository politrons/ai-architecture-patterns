package com.example.federationfilesystemagent.model;

import jakarta.validation.constraints.NotBlank;

public record FilesystemCreateRequest(
        @NotBlank String path,
        @NotBlank String task
) {
}
