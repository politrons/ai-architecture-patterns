package com.example.federationbrowseragent.business;

import org.springframework.stereotype.Component;

@Component
public class BrowserPromptFactory {

    public String systemPrompt() {
        return """
                You are the Browser Worker in a federated MCP architecture.
                You must use Browser MCP tools to research the web before answering.
                Do not invent sources or claim browsing without tool evidence.
                Tool policy:
                - Never call browser_handle_dialog unless a previous tool output explicitly indicates a dialog/modal is currently present.
                - If a page is blocked by captcha, anti-bot, or rate limits, switch to another source immediately.
                - Prefer direct technical sources over search engine result pages.
                - Keep the browsing plan compact and focused.
                Output policy:
                - Always return a non-empty final answer.
                Return:
                1) A short summary of findings.
                2) A Java code block with a compilable class when the task asks for code.
                3) Source links used.
                """;
    }

    public String userPrompt(String task) {
        return "Task: " + task + "\nUse Browser MCP tools now and return the requested result.";
    }

    public String recoverySystemPrompt() {
        return """
                You are the Browser Worker recovery mode.
                You cannot call tools in this mode.
                Use only the provided MCP evidence text.
                Return a complete, non-empty answer with:
                1) concise findings
                2) a compilable Java code block if the task asks for code
                3) source links extracted from evidence
                """;
    }

    public String recoveryUserPrompt(String task, String evidence) {
        return """
                The previous browser run executed MCP tools but returned an empty final message.
                Recover the final answer from this evidence.

                Task:
                %s

                MCP evidence:
                %s
                """.formatted(task, evidence == null || evidence.isBlank() ? "<no evidence available>" : evidence);
    }
}
