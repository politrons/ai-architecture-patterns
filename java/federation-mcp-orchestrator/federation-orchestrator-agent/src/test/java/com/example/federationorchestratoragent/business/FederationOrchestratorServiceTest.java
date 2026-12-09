package com.example.federationorchestratoragent.business;

import com.example.federationorchestratoragent.model.FederationPlan;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class FederationOrchestratorServiceTest {

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void shouldParseJsonPlanWrappedInMarkdown() {
        String raw = """
                ```json
                {
                  \"browserTask\": \"Research bubble sort in Java\",
                  \"filesystemTask\": \"Create file Bubble.java\",
                  \"githubTask\": \"Publish Bubble.java to repository\",
                  \"outputPath\": \"src/main/java/com/example/Bubble.java\"
                }
                ```
                """;

        FederationPlan plan = FederationOrchestratorService.parsePlan(raw, "fallback/Bubble.java", objectMapper);

        assertThat(plan.browserTask()).isEqualTo("Research bubble sort in Java");
        assertThat(plan.filesystemTask()).isEqualTo("Create file Bubble.java");
        assertThat(plan.githubTask()).isEqualTo("Publish Bubble.java to repository");
        assertThat(plan.outputPath()).isEqualTo("src/main/java/com/example/Bubble.java");
    }

    @Test
    void shouldExtractJavaSourceFromCodeBlock() {
        String answer = """
                Summary text
                ```java
                public class Bubble {
                    public static void sort(int[] arr) { }
                }
                ```
                Sources: https://example.com
                """;

        String source = FederationOrchestratorService.extractJavaSource(answer);

        assertThat(source).contains("public class Bubble");
        assertThat(source).doesNotContain("Summary text");
    }

    @Test
    void shouldRejectPlanThatContainsImplementationCode() {
        String raw = """
                {
                  "browserTask": "Research bubble sort in Java",
                  "filesystemTask": "Create file and write: public class Bubble { }",
                  "githubTask": "Publish Bubble.java to repository",
                  "outputPath": "src/main/java/com/example/Bubble.java"
                }
                """;

        assertThatThrownBy(() -> FederationOrchestratorService.parsePlan(raw, "fallback/Bubble.java", objectMapper))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("contains implementation code");
    }

    @Test
    void shouldFailWhenBrowserAnswerHasNoCodeBlock() {
        String answer = "I found the algorithm, but here is only a textual explanation.";

        assertThatThrownBy(() -> FederationOrchestratorService.extractJavaSource(answer))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("did not return a Java code block");
    }
}
