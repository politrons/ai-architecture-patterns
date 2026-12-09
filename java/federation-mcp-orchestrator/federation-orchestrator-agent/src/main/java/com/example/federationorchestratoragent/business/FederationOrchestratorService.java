package com.example.federationorchestratoragent.business;

import com.example.federationorchestratoragent.client.BrowserTaskRequest;
import com.example.federationorchestratoragent.client.BrowserTaskResponse;
import com.example.federationorchestratoragent.client.FilesystemCreateRequest;
import com.example.federationorchestratoragent.client.FilesystemTaskResponse;
import com.example.federationorchestratoragent.client.FilesystemWriteRequest;
import com.example.federationorchestratoragent.client.GithubPublishRequest;
import com.example.federationorchestratoragent.client.GithubPublishResponse;
import com.example.federationorchestratoragent.model.FederationExecutionRequest;
import com.example.federationorchestratoragent.model.FederationExecutionResponse;
import com.example.federationorchestratoragent.model.FederationPlan;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Instant;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

@Service
public class FederationOrchestratorService {

    private static final Logger LOGGER = LoggerFactory.getLogger(FederationOrchestratorService.class);
    private static final String BOX_TOP_BOTTOM = "+==============================================================================+";
    private static final String BOX_SEPARATOR = "+------------------------------------------------------------------------------+";
    private static final Pattern JSON_BLOCK_PATTERN = Pattern.compile("(?s)```(?:json)?\\s*(\\{.*?})\\s*```");
    private static final Pattern JAVA_BLOCK_PATTERN = Pattern.compile("(?s)```java\\s*(.*?)\\s*```");
    private static final Pattern GENERIC_BLOCK_PATTERN = Pattern.compile("(?s)```\\s*(.*?)\\s*```");
    private static final Pattern CODE_IN_TASK_PATTERN = Pattern.compile("(?is)```|\\bpublic\\s+class\\b|\\bclass\\s+\\w+\\s*\\{|\\bstatic\\s+void\\b");

    private final ChatClient chatClient;
    private final OrchestrationPromptFactory promptFactory;
    private final ObjectMapper objectMapper;
    private final ExecutorService executor;
    private final Path localRepositoriesBaseDir;

    private final RestClient browserClient;
    private final RestClient filesystemClient;
    private final RestClient githubClient;

    public FederationOrchestratorService(
            ChatClient chatClient,
            OrchestrationPromptFactory promptFactory,
            ObjectMapper objectMapper,
            ExecutorService executor,
            @Value("${federation.agents.browser.base-url:http://localhost:8091}") String browserBaseUrl,
            @Value("${federation.agents.filesystem.base-url:http://localhost:8092}") String filesystemBaseUrl,
            @Value("${federation.agents.github.base-url:http://localhost:8093}") String githubBaseUrl,
            @Value("${federation.local-repositories.base-dir:${user.home}/development}") String localRepositoriesBaseDir
    ) {
        this.chatClient = Objects.requireNonNull(chatClient, "chatClient");
        this.promptFactory = Objects.requireNonNull(promptFactory, "promptFactory");
        this.objectMapper = Objects.requireNonNull(objectMapper, "objectMapper");
        this.executor = Objects.requireNonNull(executor, "executor");
        this.localRepositoriesBaseDir = normalizeBaseDir(localRepositoriesBaseDir);

        this.browserClient = RestClient.builder().baseUrl(browserBaseUrl).build();
        this.filesystemClient = RestClient.builder().baseUrl(filesystemBaseUrl).build();
        this.githubClient = RestClient.builder().baseUrl(githubBaseUrl).build();

        LOGGER.info("Federation local repositories base directory: {}", this.localRepositoriesBaseDir);
    }

    public FederationExecutionResponse execute(FederationExecutionRequest request) {
        Objects.requireNonNull(request, "request");

        String branch = defaultIfBlank(request.branch(), "main");
        String outputPath = defaultIfBlank(request.outputPath(), "src/main/java/com/example/Bubble.java");

        LOGGER.info("Federation orchestrator received prompt for repository '{}' and output '{}'.", request.repository(), outputPath);

        String planRaw = chatClient.prompt()
                .system(promptFactory.systemPrompt())
                .user(promptFactory.userPrompt(request.prompt(), request.repository(), branch, outputPath))
                .call()
                .content();

        FederationPlan plan = parsePlan(planRaw, outputPath, objectMapper);
        LOGGER.info("Plan generated:");
        LOGGER.info("browserTask='{}'", plan.browserTask());
        LOGGER.info("filesystemTask='{}'", plan.filesystemTask());
        LOGGER.info("githubTask='{}'", plan.githubTask());
        LOGGER.info("outputPath='{}'", plan.outputPath());
        String localOutputPath = resolveLocalOutputPath(request.repository(), plan.outputPath());
        LOGGER.info(
                "Filesystem local output path resolved for repository '{}': {}",
                request.repository(),
                localOutputPath
        );

        CompletableFuture<BrowserTaskResponse> browserFuture = CompletableFuture.supplyAsync(
                () -> callBrowser(plan.browserTask()), executor);

        CompletableFuture<FilesystemTaskResponse> filesystemCreateFuture = CompletableFuture.supplyAsync(
                () -> callFilesystemCreate(localOutputPath, plan.filesystemTask()), executor);

        BrowserTaskResponse browserResponse = browserFuture.join();
        FilesystemTaskResponse filesystemCreateResponse = filesystemCreateFuture.join();

        String javaSource = extractJavaSource(browserResponse.answer());
        LOGGER.info("Java source extracted from Browser response: sourceChars={}.", javaSource.length());
        FilesystemTaskResponse filesystemWriteResponse =
                callFilesystemWrite(localOutputPath, plan.filesystemTask(), javaSource);

        GithubPublishResponse githubPublishResponse = callGithubPublish(
                request.repository(),
                branch,
                plan.outputPath(),
                javaSource,
                plan.githubTask()
        );

        return new FederationExecutionResponse(
                request.prompt(),
                request.repository(),
                branch,
                plan.outputPath(),
                localOutputPath,
                plan,
                nullToEmpty(browserResponse.answer()),
                nullToEmpty(filesystemCreateResponse.answer()),
                nullToEmpty(filesystemWriteResponse.answer()),
                nullToEmpty(githubPublishResponse.answer()),
                Instant.now()
        );
    }

    private BrowserTaskResponse callBrowser(String task) {
        Instant startedAt = Instant.now();
        logAgentInvocation("BROWSER", "TASK", """
                task:
                %s
                """.formatted(task));

        try {
            BrowserTaskResponse response = browserClient.post()
                    .uri("/api/browser/research")
                    .body(new BrowserTaskRequest(task))
                    .retrieve()
                    .body(BrowserTaskResponse.class);

            int answerChars = response == null || response.answer() == null ? 0 : response.answer().length();
            boolean ok = response != null && response.answer() != null && !response.answer().isBlank();
            if (ok) {
                logAgentCompleted("BROWSER", "TASK", startedAt, answerChars, "");
            } else {
                logAgentInvalidResponse("BROWSER", "TASK", startedAt, answerChars, "Browser agent returned an empty answer.");
            }

            if (!ok) {
                throw new IllegalStateException("Browser agent returned an empty answer.");
            }

            return response;
        } catch (RuntimeException ex) {
            logAgentFailure("BROWSER", "TASK", startedAt, ex, "");
            throw ex;
        }
    }

    private FilesystemTaskResponse callFilesystemCreate(String path, String task) {
        Instant startedAt = Instant.now();
        logAgentInvocation("FILESYSTEM", "CREATE", """
                operation: create
                path: %s
                task:
                %s
                """.formatted(path, task));

        try {
            FilesystemTaskResponse response = filesystemClient.post()
                    .uri("/api/filesystem/create")
                    .body(new FilesystemCreateRequest(path, task))
                    .retrieve()
                    .body(FilesystemTaskResponse.class);

            int answerChars = response == null || response.answer() == null ? 0 : response.answer().length();
            boolean ok = response != null && response.answer() != null && !response.answer().isBlank();
            if (ok) {
                logAgentCompleted("FILESYSTEM", "CREATE", startedAt, answerChars, "path: " + path);
            } else {
                logAgentInvalidResponse("FILESYSTEM", "CREATE", startedAt, answerChars,
                        "path: " + path + "\nreason: Filesystem create operation returned an empty answer.");
            }

            if (!ok) {
                throw new IllegalStateException("Filesystem agent create operation returned an empty answer.");
            }

            return response;
        } catch (RuntimeException ex) {
            logAgentFailure("FILESYSTEM", "CREATE", startedAt, ex, "path: " + path);
            throw ex;
        }
    }

    private FilesystemTaskResponse callFilesystemWrite(String path, String task, String content) {
        Instant startedAt = Instant.now();
        logAgentInvocation("FILESYSTEM", "WRITE", """
                operation: write
                path: %s
                task:
                %s
                content:
                %s
                """.formatted(path, task, content == null ? "" : content));

        try {
            FilesystemTaskResponse response = filesystemClient.post()
                    .uri("/api/filesystem/write")
                    .body(new FilesystemWriteRequest(path, task, content))
                    .retrieve()
                    .body(FilesystemTaskResponse.class);

            int answerChars = response == null || response.answer() == null ? 0 : response.answer().length();
            boolean ok = response != null && response.answer() != null && !response.answer().isBlank();
            if (ok) {
                logAgentCompleted("FILESYSTEM", "WRITE", startedAt, answerChars, "path: " + path);
            } else {
                logAgentInvalidResponse("FILESYSTEM", "WRITE", startedAt, answerChars,
                        "path: " + path + "\nreason: Filesystem write operation returned an empty answer.");
            }

            if (!ok) {
                throw new IllegalStateException("Filesystem agent write operation returned an empty answer.");
            }

            return response;
        } catch (RuntimeException ex) {
            logAgentFailure("FILESYSTEM", "WRITE", startedAt, ex, "path: " + path);
            throw ex;
        }
    }

    private GithubPublishResponse callGithubPublish(String repository, String branch, String path, String content, String task) {
        Instant startedAt = Instant.now();
        logAgentInvocation("GITHUB", "PUBLISH", """
                repository: %s
                branch: %s
                path: %s
                task:
                %s
                content:
                %s
                """.formatted(repository, branch, path, task, content == null ? "" : content));

        try {
            GithubPublishResponse response = githubClient.post()
                    .uri("/api/github/publish")
                    .body(new GithubPublishRequest(repository, branch, path, content, task))
                    .retrieve()
                    .body(GithubPublishResponse.class);

            int answerChars = response == null || response.answer() == null ? 0 : response.answer().length();
            boolean ok = response != null && response.answer() != null && !response.answer().isBlank();
            if (ok) {
                logAgentCompleted("GITHUB", "PUBLISH", startedAt, answerChars,
                        "repository: " + repository + "\npath: " + path);
            } else {
                logAgentInvalidResponse("GITHUB", "PUBLISH", startedAt, answerChars,
                        "repository: " + repository + "\npath: " + path
                                + "\nreason: GitHub publish operation returned an empty answer.");
            }

            if (!ok) {
                throw new IllegalStateException("GitHub agent publish operation returned an empty answer.");
            }

            return response;
        } catch (RuntimeException ex) {
            logAgentFailure("GITHUB", "PUBLISH", startedAt, ex,
                    "repository: " + repository + "\npath: " + path);
            throw ex;
        }
    }

    private void logAgentInvocation(String agentName, String operation, String payload) {
        logBoxInfo(agentName, "INVOKE:" + operation, payload);
    }

    private void logAgentCompleted(String agentName, String operation, Instant startedAt, int answerChars, String extra) {
        String body = """
                status: OK
                durationMs: %s
                answerChars: %s
                message: Agent %s finished successfully.
                """.formatted(elapsedMillis(startedAt), answerChars, agentName);
        logBoxInfo(agentName, "COMPLETED:" + operation, appendExtra(body, extra));
    }

    private void logAgentInvalidResponse(String agentName, String operation, Instant startedAt, int answerChars, String reason) {
        String body = """
                status: INVALID_RESPONSE
                durationMs: %s
                answerChars: %s
                reason: %s
                """.formatted(elapsedMillis(startedAt), answerChars, reason);
        logBoxWarn(agentName, "INVALID_RESPONSE:" + operation, body);
    }

    private void logAgentFailure(String agentName, String operation, Instant startedAt, RuntimeException ex, String extra) {
        String body = """
                status: FAIL
                durationMs: %s
                message: %s
                """.formatted(elapsedMillis(startedAt), nullToEmpty(ex.getMessage()));
        logBoxError(agentName, "FAIL:" + operation, appendExtra(body, extra), ex);
    }

    private void logBoxInfo(String agentName, String stage, String body) {
        LOGGER.info("\n{}\n", formatBox(agentName, stage, body));
    }

    private void logBoxWarn(String agentName, String stage, String body) {
        LOGGER.warn("\n{}\n", formatBox(agentName, stage, body));
    }

    private void logBoxError(String agentName, String stage, String body, RuntimeException ex) {
        LOGGER.error("\n{}\n", formatBox(agentName, stage, body), ex);
    }

    private static String formatBox(String agentName, String stage, String body) {
        StringBuilder builder = new StringBuilder();
        builder.append(BOX_TOP_BOTTOM).append('\n');
        builder.append("| [FEDERATION][AGENT:").append(agentName).append("][").append(stage).append("]").append('\n');
        builder.append(BOX_SEPARATOR).append('\n');

        String normalizedBody = nullToEmpty(body);
        if (normalizedBody.isBlank()) {
            builder.append("| (empty)").append('\n');
        } else {
            String[] lines = normalizedBody.split("\\R", -1);
            for (String line : lines) {
                builder.append("| ").append(line).append('\n');
            }
        }

        builder.append(BOX_TOP_BOTTOM);
        return builder.toString();
    }

    private static String appendExtra(String body, String extra) {
        if (extra == null || extra.isBlank()) {
            return body;
        }
        return body + extra + "\n";
    }

    static FederationPlan parsePlan(String rawPlan, String fallbackOutputPath, ObjectMapper objectMapper) {
        String plan = nullToEmpty(rawPlan).trim();

        if (plan.isEmpty()) {
            throw new IllegalStateException("Orchestrator returned an empty plan.");
        }

        Matcher matcher = JSON_BLOCK_PATTERN.matcher(plan);
        String json = matcher.find() ? matcher.group(1) : plan;

        try {
            JsonNode root = objectMapper.readTree(json);
            String browserTask = textValue(root, "browserTask");
            String filesystemTask = textValue(root, "filesystemTask");
            String githubTask = textValue(root, "githubTask");
            String outputPath = defaultIfBlank(textValue(root, "outputPath"), fallbackOutputPath);

            if (browserTask.isBlank() || filesystemTask.isBlank() || githubTask.isBlank()) {
                throw new IllegalStateException("Plan is missing required tasks.");
            }

            FederationPlan federationPlan = new FederationPlan(browserTask, filesystemTask, githubTask, outputPath);
            ensureDelegatedPlan(federationPlan);
            return federationPlan;
        } catch (Exception ex) {
            throw new IllegalStateException("Failed to parse orchestrator plan JSON: " + ex.getMessage(), ex);
        }
    }

    static String extractJavaSource(String browserAnswer) {
        String answer = nullToEmpty(browserAnswer);

        Matcher javaMatcher = JAVA_BLOCK_PATTERN.matcher(answer);
        if (javaMatcher.find()) {
            String source = javaMatcher.group(1).trim();
            ensureLooksLikeJavaSource(source);
            return source;
        }

        Matcher genericMatcher = GENERIC_BLOCK_PATTERN.matcher(answer);
        if (genericMatcher.find()) {
            String source = genericMatcher.group(1).trim();
            ensureLooksLikeJavaSource(source);
            return source;
        }

        throw new IllegalStateException(
                "Browser worker did not return a Java code block. Orchestrator is not allowed to synthesize source code."
        );
    }

    private static String textValue(JsonNode root, String field) {
        JsonNode node = root.get(field);
        return node == null || node.isNull() ? "" : node.asText("").trim();
    }

    private static String nullToEmpty(String value) {
        return value == null ? "" : value;
    }

    private static String defaultIfBlank(String value, String fallback) {
        return value == null || value.isBlank() ? fallback : value;
    }

    private static long elapsedMillis(Instant startedAt) {
        return Duration.between(startedAt, Instant.now()).toMillis();
    }

    private String resolveLocalOutputPath(String repository, String outputPath) {
        String repositoryName = repositoryName(repository);
        String normalizedOutputPath = normalizeRelativeOutputPath(outputPath);

        Path resolvedPath = localRepositoriesBaseDir
                .resolve(repositoryName)
                .resolve(normalizedOutputPath)
                .normalize();

        if (!resolvedPath.startsWith(localRepositoriesBaseDir)) {
            throw new IllegalStateException(
                    "Resolved output path escapes local repositories base directory: " + resolvedPath
            );
        }

        return resolvedPath.toString();
    }

    private static Path normalizeBaseDir(String configuredBaseDir) {
        String effectiveBaseDir = defaultIfBlank(configuredBaseDir, System.getProperty("user.home"));
        try {
            return Paths.get(effectiveBaseDir).toAbsolutePath().normalize();
        } catch (InvalidPathException ex) {
            throw new IllegalArgumentException("Invalid federation.local-repositories.base-dir: " + configuredBaseDir, ex);
        }
    }

    private static String repositoryName(String repository) {
        String trimmed = defaultIfBlank(repository, "").trim();
        if (trimmed.isBlank()) {
            throw new IllegalArgumentException("repository must not be blank");
        }

        if (trimmed.startsWith("https://github.com/")) {
            trimmed = trimmed.substring("https://github.com/".length());
        }
        if (trimmed.endsWith(".git")) {
            trimmed = trimmed.substring(0, trimmed.length() - 4);
        }

        String[] segments = trimmed.split("/");
        if (segments.length < 2 || segments[1].isBlank()) {
            throw new IllegalArgumentException("repository must follow owner/name or https://github.com/owner/name");
        }

        return segments[1].trim();
    }

    private static String normalizeRelativeOutputPath(String outputPath) {
        String raw = defaultIfBlank(outputPath, "").trim();
        if (raw.isBlank()) {
            throw new IllegalArgumentException("outputPath must not be blank");
        }

        String withoutLeadingSlash = raw.replace('\\', '/').replaceFirst("^/+", "");
        Path relativePath = Paths.get(withoutLeadingSlash).normalize();
        if (relativePath.isAbsolute() || relativePath.startsWith("..")) {
            throw new IllegalArgumentException("outputPath must be a safe relative path: " + outputPath);
        }
        return relativePath.toString();
    }

    private static void ensureDelegatedPlan(FederationPlan plan) {
        validateTaskHasNoImplementation("browserTask", plan.browserTask());
        validateTaskHasNoImplementation("filesystemTask", plan.filesystemTask());
        validateTaskHasNoImplementation("githubTask", plan.githubTask());
    }

    private static void validateTaskHasNoImplementation(String taskName, String taskValue) {
        if (taskValue == null || taskValue.isBlank()) {
            throw new IllegalStateException("Plan task '" + taskName + "' cannot be blank.");
        }
        if (CODE_IN_TASK_PATTERN.matcher(taskValue).find()) {
            throw new IllegalStateException(
                    "Plan task '" + taskName + "' contains implementation code. Orchestrator must delegate, not implement."
            );
        }
    }

    private static void ensureLooksLikeJavaSource(String source) {
        String normalized = nullToEmpty(source).trim();
        if (normalized.isBlank() || !normalized.contains("class ")) {
            throw new IllegalStateException(
                    "Browser worker returned a code block, but it does not look like Java source."
            );
        }
    }
}
