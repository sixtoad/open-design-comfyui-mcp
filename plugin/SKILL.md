---
name: open-design-comfy-mcp
description: Generate an Open Design project asset through the configured ComfyUI MCP server.
---

# Open Design ComfyUI media workflow

Use this scenario only for an active Open Design project and only after confirming
that its `media/` directory is the intended output location. The `comfy-mcp` server
runs inside the Qwen execution environment; it reaches ComfyUI through the endpoint
configured by the deployment owner.

1. Call `server_info` first. Confirm the ComfyUI connection, the available models,
   and the nodes required by the requested workflow. If it reports an error, show
   that diagnostic and stop.
2. Build or select a workflow that uses only the reported models and nodes. Call
   the server's workflow validation operation before submitting it. If validation
   fails, return its diagnostics and do not submit a job.
3. Submit the validated workflow with the server's job-submission operation. Record
   the job identifier and use the server's status/wait operation until it reaches a
   terminal state. On failure, retrieve and report ComfyUI diagnostics; never claim
   that an asset was generated.
4. On success, retrieve the completed output bytes using the server's output
   operation. Copy them to the active project at `media/<descriptive-filename>`.
   Do not move or delete the original ComfyUI output.
5. Verify the copied file exists and is non-empty before responding. Reference the
   project-local `media/` path in the response. If copying fails, report that error
   explicitly and do not report a success artifact.

Never invent model availability, workflow validation, job completion, or output
paths. Do not use this scenario to install models, custom nodes, or ComfyUI itself.
