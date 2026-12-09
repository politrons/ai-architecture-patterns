package com.example.federationgithubagent.util;

import java.util.Locale;
import java.util.Objects;

public record RepositoryCoordinates(String owner, String name) {

    public RepositoryCoordinates {
        if (owner == null || owner.isBlank() || name == null || name.isBlank()) {
            throw new IllegalArgumentException("repository must follow owner/name format");
        }
    }

    public static RepositoryCoordinates parse(String repository) {
        Objects.requireNonNull(repository, "repository");
        String trimmed = repository.trim();

        if (trimmed.startsWith("https://github.com/")) {
            trimmed = trimmed.substring("https://github.com/".length());
        }

        String[] parts = trimmed.split("/");
        if (parts.length < 2) {
            throw new IllegalArgumentException("repository must follow owner/name format");
        }

        String owner = parts[0].trim().toLowerCase(Locale.ROOT);
        String name = parts[1].trim();

        if (owner.isBlank() || name.isBlank()) {
            throw new IllegalArgumentException("repository must follow owner/name format");
        }

        return new RepositoryCoordinates(owner, name);
    }

    public String value() {
        return owner + "/" + name;
    }
}
