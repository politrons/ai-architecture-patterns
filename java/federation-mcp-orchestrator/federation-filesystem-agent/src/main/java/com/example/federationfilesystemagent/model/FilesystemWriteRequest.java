package com.example.federationfilesystemagent.model;

import jakarta.validation.constraints.NotBlank;

public record FilesystemWriteRequest(
        @NotBlank String path,
        @NotBlank String task,
        @NotBlank String content
) {
}
