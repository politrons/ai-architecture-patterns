# Project layout

- Put small, focused Python examples in `patterns/`. Use `use-cases/` for applications that combine several patterns. Keep the Java projects under `java/`.

For every Python project and proof of concept in this repository:

- Use the repository root `.venv` for all Python modules and the IDE. Resolve dependencies together in the root requirements files and test affected modules when changing shared versions.
- Put application code, including entry points and agents, in `src/`.
- Put tests, fixtures, and test helpers in a sibling `tests/` directory.
- Keep Python source and test files out of the project root.
- Prefix Python functions and methods used only within their own module with a single underscore (`_`). Define public functions and methods first, followed by private helpers in each module or class.
- The only exception is the module entry point `main()`. Keep its name public and define it last, after all private helpers, immediately before the `if __name__ == "__main__":` block that calls it.
- When moving files, update imports, resource paths, and README commands. Verify the documented startup command and run the test suite from the project directory.

# Library-first design

- Write the smallest working example of the pattern. Keep fixed POC values as local constants. Skip generic configuration, concurrency controls and production edge cases unless the pattern requires them or the user requests them.
- Use each proof of concept to explore the library's native capabilities. Check the installed version for built-in features, configuration and extension points before writing custom code.
- Keep application code minimal. Only implement behavior the library lacks or whose built-in implementation conflicts with the pattern being demonstrated.
- When custom code is necessary, briefly explain the gap and test that behavior.
- For every DSPy signature, declare only the fields in the class. Use `SignatureName.with_instructions(...)` when constructing the predictor so the prompt is explicit. Keep task instructions out of class docstrings.

# Documenting patterns

- For each pattern, explain non-obvious behavior such as decorators, annotations, dependency injection and lifecycle hooks. Use one or two short sentences next to the relevant code.
- Name the component that acts, when it runs and what it changes or returns. If the behavior spans multiple steps, trace one concrete example in the README. Skip comments that just repeat the code.
