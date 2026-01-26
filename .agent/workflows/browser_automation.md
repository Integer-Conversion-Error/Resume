---
description: Run a browser automation task using the browser-use tool
---

To run a browser automation task, use the following steps:

1. **Ensure Prerequisites**:
   - You must have `uv` installed.
   - You must have a `GOOGLE_API_KEY` set in `k:\Self Improvement\Coding\Resume\browser-use\.env`.


2. **Run the Task**:
   - Use the `run_command` tool to execute the `browser_task.py` script.
   
   Example command:
   ```powershell
   cd 'k:\Self Improvement\Coding\Resume\browser-use'
   uv run browser_task.py "Go to google.com and find out who won the super bowl in 2024"
   ```

   **Note**: 
   - The script uses Google Gemini 2.0 Flash model.
   - It is configured to use your **existing Chrome profile** by default.
   - **IMPORTANT**: You must **CLOSE ALL CHROME INSTANCES** before running this, otherwise it will fail to attach to the profile.


// turbo
3. **Check Output**:
   - The script will print the result of the task to the console.
