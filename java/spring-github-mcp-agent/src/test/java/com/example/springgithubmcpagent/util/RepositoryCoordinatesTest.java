package com.example.springgithubmcpagent.util;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class RepositoryCoordinatesTest {

    @Test
    void shouldParseNormalizedRepositoryCoordinates() {
        RepositoryCoordinates coordinates = RepositoryCoordinates.parse("spring-projects/spring-ai");

        assertThat(coordinates.owner()).isEqualTo("spring-projects");
        assertThat(coordinates.name()).isEqualTo("spring-ai");
        assertThat(coordinates.value()).isEqualTo("spring-projects/spring-ai");
    }

    @Test
    void shouldParseGitHubRepositoryUrl() {
        RepositoryCoordinates coordinates = RepositoryCoordinates.parse("https://github.com/spring-projects/spring-ai");

        assertThat(coordinates.owner()).isEqualTo("spring-projects");
        assertThat(coordinates.name()).isEqualTo("spring-ai");
        assertThat(coordinates.value()).isEqualTo("spring-projects/spring-ai");
    }

    @Test
    void shouldParseGitHubRepositoryUrlWithTrailingSlash() {
        RepositoryCoordinates coordinates = RepositoryCoordinates.parse("https://github.com/spring-projects/spring-ai/");

        assertThat(coordinates.value()).isEqualTo("spring-projects/spring-ai");
    }

    @Test
    void shouldRejectRepositoryWithoutOwnerAndName() {
        assertThatThrownBy(() -> RepositoryCoordinates.parse("spring-ai"))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("owner/name");
    }
}
