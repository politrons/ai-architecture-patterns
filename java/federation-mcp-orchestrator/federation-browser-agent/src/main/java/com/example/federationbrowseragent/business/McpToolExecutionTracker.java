package com.example.federationbrowseragent.business;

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

    public static String successfulEvidence(int maxEvents, int maxCharsPerOutput) {
        List<ToolEvent> successful = EXECUTION_STATS.get().events.stream()
                .filter(ToolEvent::success)
                .toList();

        if (successful.isEmpty()) {
            return "";
        }

        int fromIndex = Math.max(0, successful.size() - Math.max(1, maxEvents));
        List<ToolEvent> tail = successful.subList(fromIndex, successful.size());

        StringBuilder builder = new StringBuilder();
        for (int i = 0; i < tail.size(); i++) {
            ToolEvent event = tail.get(i);
            builder.append("Event ").append(i + 1).append('\n')
                    .append("Tool: ").append(event.toolName()).append('\n')
                    .append("Input: ").append(event.toolInput()).append('\n')
                    .append("Output:\n")
                    .append(truncate(event.toolOutput(), maxCharsPerOutput))
                    .append("\n---\n");
        }
        return builder.toString();
    }

    public static void clear() {
        EXECUTION_STATS.remove();
    }

    private static String safe(String text) {
        return text == null ? "" : text.trim();
    }

    private static String truncate(String text, int maxChars) {
        if (text == null) {
            return "";
        }
        if (maxChars <= 0 || text.length() <= maxChars) {
            return text;
        }
        return text.substring(0, maxChars) + "...(truncated)";
    }
}
