---
description: How to use the prompt library to find and save prompts
---

# Using the Prompt Library

This project includes a self-improving prompt library. Use it to find
proven prompt templates for your tasks and to save successful prompts back.

## Mode Awareness

Before saving any feedback, check the current feedback mode. The system supports three modes:
- `mcp`: Feedback MUST flow through the MCP server.
- `direct`: MCP write tools are disabled; you MUST use the REST API.
- `auto`: Both MCP and REST API are available.

// turbo
1. Check current mode:
```bash
curl http://127.0.0.1:8000/api/mode
```
Or use the MCP tool `get_current_mode()`.

## Finding a Prompt

If you have access to the `prompt-lib` MCP server, use the
`search_prompts` or `generate_prompt` tool directly.

If MCP is not available, call the REST API:

// turbo
1. Search for a matching prompt:
```bash
curl -X POST http://127.0.0.1:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"requirement": "YOUR REQUIREMENT HERE", "refine": true}'
```

## Saving a Successful Prompt (Feedback Loop)

After successfully implementing a feature using a prompt, save it back
to the library so it can be reused and improved:

If you have MCP access, use the `save_successful_prompt` tool with:
- `requirement`: The original task description
- `prompt_used`: The prompt text that worked
- `notes`: Any tweaks or constraints you added

If MCP is not available:

// turbo
2. Save via REST API:
```bash
curl -X POST http://127.0.0.1:8000/api/save \
  -H "Content-Type: application/json" \
  -d '{
    "requirement_text": "The original requirement",
    "used_prompt": "The prompt that worked",
    "notes": "Any implementation notes"
  }'
```

## Browsing the Library

// turbo
3. List all prompts:
```bash
curl http://127.0.0.1:8000/api/prompts
```

// turbo
4. Filter by domain:
```bash
curl http://127.0.0.1:8000/api/prompts?domain=frontend
```
