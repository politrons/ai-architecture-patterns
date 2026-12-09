package com.example.federationgithubagent.business;

import java.util.ArrayList;
import java.util.List;

/**
 * Tracks MCP tool execution stats per request thread so the worker can reject responses that bypass
 * MCP calls or only produce failed tool attempts.
 */
public final class McpToolExecutionTracker {

    public record ToolEvent(String toolName, String toolInput, String toolOutput, boolean success) {
    }

    private static final class ExecutionStats {
        private int attempts;
        private int successes;
        private int errors;
        private String lastErrorMessage;
        private final List<ToolEvent> events;

        private ExecutionStats() {
            this.events = new ArrayList<>();
        }
    }

    private static final ThreadLocal<ExecutionStats> EXECUTION_STATS =
            ThreadLocal.withInitial(ExecutionStats::new);

    private McpToolExecutionTracker() {
    }

    public static void reset() {
        EXECUTION_STATS.set(new ExecutionStats());
    }

    public static void recordAttempt() {
        EXECUTION_STATS.get().attempts++;
    }

    public static void recordSuccess(String toolName, String toolInput, String toolOutput) {
        ExecutionStats current = EXECUTION_STATS.get();
        current.successes++;
        current.events.add(new ToolEvent(toolName, safe(toolInput), safe(toolOutput), true));
    }

    public static void recordError(String toolName, String toolInput, String errorMessage) {
        ExecutionStats current = EXECUTION_STATS.get();
        current.errors++;
        current.lastErrorMessage = errorMessage;
        current.events.add(new ToolEvent(toolName, safe(toolInput), safe(errorMessage), false));
    }

    public static int attemptCount() {
        return EXECUTION_STATS.get().attempts;
    }

    public static int successCount() {
        return EXECUTION_STATS.get().successes;
    }

    public static int errorCount() {
        return EXECUTION_STATS.get().errors;
    }

    public static String lastErrorMessage() {
        return EXECUTION_STATS.get().lastErrorMessage;
    }

    public static List<ToolEvent> events() {
        return List.copyOf(EXECUTION_STATS.get().events);
    }

    public static void clear() {
        EXECUTION_STATS.remove();
    }

    private static String safe(String text) {
        return text == null ? "" : text.trim();
    }
}
