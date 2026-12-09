const { cpSync, mkdirSync, rmSync } = require("fs");
const { join, resolve } = require("path");

const extensionRoot = resolve(__dirname, "..");
const repoRoot = resolve(extensionRoot, "..");
const backendRoot = join(extensionRoot, "backend");

rmSync(backendRoot, { recursive: true, force: true });
mkdirSync(join(backendRoot, "src"), { recursive: true });

cpSync(join(repoRoot, "src", "open_agent_coding"), join(backendRoot, "src", "open_agent_coding"), {
  recursive: true,
  filter: (source) => !source.includes("__pycache__") && !source.endsWith(".pyc"),
});
cpSync(join(repoRoot, "pyproject.toml"), join(backendRoot, "pyproject.toml"));
cpSync(join(repoRoot, "fast-agent.yaml"), join(backendRoot, "fast-agent.yaml"));
