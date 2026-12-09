package com.example.federationfilesystemagent.business;

/**
 * Tracks MCP tool execution stats per request thread so the worker can reject responses that bypass
 * MCP calls or only produce failed tool attempts.
 */
public final class McpToolExecutionTracker {

    private record ExecutionStats(int attempts, int successes, int errors) {
    }

    private static final ThreadLocal<ExecutionStats> EXECUTION_STATS =
            ThreadLocal.withInitial(() -> new ExecutionStats(0, 0, 0));

    private McpToolExecutionTracker() {
    }

    public static void reset() {
        EXECUTION_STATS.set(new ExecutionStats(0, 0, 0));
    }

    public static void recordAttempt() {
        ExecutionStats current = EXECUTION_STATS.get();
        EXECUTION_STATS.set(new ExecutionStats(current.attempts() + 1, current.successes(), current.errors()));
    }

    public static void recordSuccess() {
        ExecutionStats current = EXECUTION_STATS.get();
        EXECUTION_STATS.set(new ExecutionStats(current.attempts(), current.successes() + 1, current.errors()));
    }

    public static void recordError() {
        ExecutionStats current = EXECUTION_STATS.get();
        EXECUTION_STATS.set(new ExecutionStats(current.attempts(), current.successes(), current.errors() + 1));
    }

    public static int attemptCount() {
        return EXECUTION_STATS.get().attempts();
    }

    public static int successCount() {
        return EXECUTION_STATS.get().successes();
    }

    public static int errorCount() {
        return EXECUTION_STATS.get().errors();
    }

    public static void clear() {
        EXECUTION_STATS.remove();
    }
}
