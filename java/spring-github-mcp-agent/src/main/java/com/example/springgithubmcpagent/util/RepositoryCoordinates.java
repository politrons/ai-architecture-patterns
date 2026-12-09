package com.example.springgithubmcpagent.util;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.Objects;
import java.util.regex.Pattern;

/**
 * Normalized GitHub repository coordinates used to scope prompts and requests.
 *
 * @param owner repository owner or organization
 * @param name repository name
 */
public record RepositoryCoordinates(String owner, String name) {

    private static final Pattern REPOSITORY_PATTERN = Pattern.compile("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$");
    private static final String INVALID_REPOSITORY_MESSAGE =
            "repository must use owner/name format or a GitHub repository URL such as https://github.com/owner/name";

    /**
     * Validates and normalizes repository coordinates.
     */
    public RepositoryCoordinates {
        owner = requireText(owner, "owner");
        name = requireText(name, "name");
    }

    /**
     * Parses a repository string and returns structured coordinates. Supported inputs are
     * `owner/name` and GitHub repository URLs such as `https://github.com/owner/name`.
     *
     * @param repository repository identifier provided by the API caller
     * @return parsed repository coordinates
     */
    public static RepositoryCoordinates parse(String repository) {
        Objects.requireNonNull(repository, "repository");
        String normalized = normalize(repository);
        if (!REPOSITORY_PATTERN.matcher(normalized).matches()) {
            throw new IllegalArgumentException(INVALID_REPOSITORY_MESSAGE);
        }

        String[] segments = normalized.split("/", 2);
        return new RepositoryCoordinates(segments[0], segments[1]);
    }

    /**
     * Returns the normalized `owner/name` form used in prompts and responses.
     *
     * @return normalized repository string
     */
    public String value() {
        return owner + "/" + name;
    }

    private static String requireText(String value, String fieldName) {
        Objects.requireNonNull(value, fieldName);
        String trimmed = value.trim();
        if (trimmed.isEmpty()) {
            throw new IllegalArgumentException(fieldName + " must not be blank");
        }
        return trimmed;
    }

    private static String normalize(String repository) {
        String trimmed = repository.trim();
        if (trimmed.isEmpty()) {
            throw new IllegalArgumentException(INVALID_REPOSITORY_MESSAGE);
        }

        if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
            return normalizeGithubUrl(trimmed);
        }

        return stripTrailingSlash(trimmed);
    }

    private static String normalizeGithubUrl(String repositoryUrl) {
        try {
            URI uri = new URI(repositoryUrl);
            String host = uri.getHost();
            if (host == null || (!host.equalsIgnoreCase("github.com") && !host.equalsIgnoreCase("www.github.com"))) {
                throw new IllegalArgumentException(INVALID_REPOSITORY_MESSAGE);
            }

            String path = stripTrailingSlash(uri.getPath() == null ? "" : uri.getPath().trim());
            if (path.startsWith("/")) {
                path = path.substring(1);
            }

            String[] segments = path.split("/");
            if (segments.length < 2) {
                throw new IllegalArgumentException(INVALID_REPOSITORY_MESSAGE);
            }

            return segments[0] + "/" + segments[1];
        } catch (URISyntaxException exception) {
            throw new IllegalArgumentException(INVALID_REPOSITORY_MESSAGE, exception);
        }
    }

    private static String stripTrailingSlash(String value) {
        if (value.endsWith("/")) {
            return value.substring(0, value.length() - 1);
        }
        return value;
    }
}
