package com.example.federationfilesystemagent.web;

import com.example.federationfilesystemagent.business.FilesystemAssistantService;
import com.example.federationfilesystemagent.model.FilesystemCreateRequest;
import com.example.federationfilesystemagent.model.FilesystemTaskResponse;
import com.example.federationfilesystemagent.model.FilesystemWriteRequest;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/filesystem")
public class FilesystemAssistantController {

    private final FilesystemAssistantService assistantService;

    public FilesystemAssistantController(FilesystemAssistantService assistantService) {
        this.assistantService = assistantService;
    }

    @PostMapping("/create")
    public FilesystemTaskResponse create(@Valid @RequestBody FilesystemCreateRequest request) {
        return assistantService.createFile(request);
    }

    @PostMapping("/write")
    public FilesystemTaskResponse write(@Valid @RequestBody FilesystemWriteRequest request) {
        return assistantService.writeFile(request);
    }
}
