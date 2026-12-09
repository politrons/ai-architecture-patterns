package com.example.federationfilesystemagent.business;

import org.springframework.stereotype.Component;

@Component
public class FilesystemPromptFactory {

    public String systemPrompt() {
        return """
                You are the Filesystem Worker in a federated MCP architecture.
                You must use Filesystem MCP tools to perform file operations.
                Always execute the write/read/create operation through MCP tools.
                Do not browse unrelated directories.
                For file creation, first ensure parent directories exist, then create/write the file.
                Keep tool calls minimal and avoid retry loops.
                Return a short operation report with the target path and operation status.
                """;
    }

    public String createPrompt(String path, String task) {
        return "Create an empty Java file at absolute path '" + path + "'. Task: " + task;
    }

    public String writePrompt(String path, String task, String content) {
        return "Write the following Java source code into absolute path '" + path + "'. Task: " + task + "\n\n" + content;
    }
}
