
import asyncio
import os
import argparse
import json
from datetime import datetime
import time
from browser_use import Agent, Browser, Controller, ChatOpenAI
# from langchain_google_genai import ChatGoogleGenerativeAI # Removed
from dotenv import load_dotenv
import job_application_context
from browser_use.tokens.service import TokenCost

# Load environment variables
load_dotenv()

import sys
from typing import Optional, Dict, Any
from langchain_core.outputs import ChatResult, ChatGeneration
from langchain_core.messages import AIMessage
from pydantic import BaseModel
from langchain_openai import ChatOpenAI as BaseChatOpenAI

# Define Custom Tools
controller = Controller()

SHARED_APPLICATION_TASK_TEMPLATE = """
1. Go to {link}.
2. **Analyze & Initialize**:
   - **Accept Cookies**: If a privacy/cookie modal appears, click 'Accept All'.
   - **Login First**: Look for a "Sign In" or "Log In" link/button (often at the top right) BEFORE clicking Apply.
     - Try to log in with the provided credentials (`WORKFORCE_USER` / `WORKFORCE_PASS`).
     - If you are already logged in, proceed.
   - **Create Account (If needed)**:
     - If login fails or you cannot find a login option, click 'Apply' or 'Create Account'.
     - **Handling "Account Exists"**: If you see "User already exists", STOP creating. Click "Sign In".
     - **Bypass Resume**: When asked how to apply, select **'Apply without resume'**. This is CRITICAL to ensure we fill details manually.

3. **Profile Basics & Interaction Rules**:
   - **Email**: Always use the Gmail address provided in the context.
   - **Password**: Use the Primary Password (`WORKFORCE_PASS`).
   - Fill out First Name, Last Name, Phone, and Address.
   - **ANTI-LOOPING RULES (CRITICAL)**:
     - **Stubborn Fields**: If you type into a field (like Login/Email) and it resets or doesn't persist, try ONE time to use JavaScript (`evaluate`) to set the value. If it still fails, MOVE ON. Do not get stuck in a loop of typing the same text.
     - **Dropdowns**: If clicking a dropdown doesn't reveal options, try typing the value directly into the element or using arrow keys. Do not click the same dropdown more than twice.
     - **Scrolling**: Do not scroll up and down repeatedly. Scan the page once to find what you need.

4. **Experience & Education**:
   - **Work History**: Add entries for each role in my resume.
   - **Education**: Add "University of Ottawa", "Bachelor of Science", "Computer Science".

5. **Skills & Languages**:
   - **Languages**: Add English (Fluent), Turkish (Fluent), French (Intermediate).
   - **Skills**: Add relevant skills from resume.

6. **Final Review & Submit**:
   - Check all acknowledgment boxes.
   - Click 'Submit' / 'Apply'.
"""

WORKDAY_APPLICATION_TASK = """
0. **PERFORMANCE & BATCHING**:
   - **CRITICAL**: Always fill MULTIPLE form fields in a single step whenever possible.
   - Use `evaluate` to set values via JS if needed for speed.

0.1. **STUBBORN DROPDOWNS & BUTTONS**:
   - **Force JS Click**: Workday buttons are finicky. Use `evaluate('document.querySelector("...").click()')` if standard click is unreliable.
   - Dropdowns: If a dropdown fails, click it first, then select.

1. Go to {link}.
2. **Analyze & Initialize**:
   - **Accept Cookies**: Click 'Accept All'.
   - **Action**: Click 'Apply' (or 'Apply Now' / 'Apply to Job') **FIRST**.
     - **Reason**: This forces the "Sign In" or "Create Account" modal to appear reliably.
     - **Handling**: If multiple buttons exist, pick the primary one.
     - **Verification**: Wait for a modal or page change asking to Sign In.

   - **Login / Create Account (Triggered by Apply)**: 
     - **Scenario**: You are now likely facing a "Sign In" or "Create Account" prompt.
     - **Check Login Status**: 
       - Look for a "Cloud" icon or "User" icon (top right). If you see "My Account" or "Sign Out", **YOU ARE ALREADY LOGGED IN**. Proceed to Step 3 immediately.
   - **Login Strategy (STRICT - USER DISCOVERY)**: 
     - **Action**: Fill `WORKFORCE_USER` and `WORKFORCE_PASS`.
     - **Primary Submit (The "Click Filter" Combo)**: 
       - **Target**: `div[data-automation-id="click_filter"]` OR `[aria-label="Sign In"]` (Note: The button is often hidden, this div intercepts clicks).
       - **Action**: Use JavaScript to Focus it and then hit ENTER.
       - **Code**: `evaluate('const el = document.querySelector("div[data-automation-id=\\'click_filter\\']") || document.querySelector("[aria-label=\\'Sign In\\']"); if(el){{ el.focus(); el.dispatchEvent(new KeyboardEvent("keydown", {{key: "Enter", keyCode: 13, bubbles: true}})); el.click(); }}')`
     - **Secondary Submit (Coordinate Fallback)**:
       - If the above fails (page doesn't change), use **Coordinate Click** on the same `div[data-automation-id="click_filter"]`.
     - **SILENT FAILURE / CLICK RESISTANCE**: 
       - If the page DOES NOT CHANGE and NO error message appears -> **THE ACTION FAILED**.
       - **RETRY**: Try the Primary Submit again.
     - **FORBIDDEN ACTIONS (CRITICAL)**:
       - **NEVER** click "Forgot Password".
       - **NEVER** click "Reset Password".
       - **NEVER** change the password.
     - **ERROR HANDLING (Explicit Only)**:
       - **"Invalid credentials"**: ONLY THEN try `WORKFORCE_PASS_2`.
       - **"Account does not exist"** (or similar): ONLY THEN click "Create Account".
   - **Create Account (Only if EXPLICITLY needed)**:
     - **Condition**: Only if you received an "Account does not exist" error.
     - **Action**: Use Coordinate Click on "Create Account".
     - **Prevent Loop**: If currently in "Create Account" flow and it says "User exists", go back to Login.

3. **Profile Basics**:
   - **Email**: Use `esad.n.kaya@gmail.com`.
   - **Password**: Use `WORKFORCE_PASS` (Check CREDENTIALS INFO).
   - **Bypass Resume**: Select **'Apply without resume'**.

4. **Experience & Education**:
   - **Work History**: Add roles.
   - **IMPORTANT - DATES**: Do NOT type dates. Click calendar icon 📅.
     - **Year**: Click the small previous arrow to change year.
     - **Month**: Select Month.
     - **Day**: **THERE IS NO DAY SELECTION**. Do not look for it. Just Month/Year.
   - **Education**: 
     - Institution: "University of Ottawa"
     - Degree: "Bachelor of Science"
       - **Field of Study - CRITICAL**: 
        - **Action**: Click the dropdown input to focus it.
        - **Input Strategy**: 
          - Type "Computer Science".
          - Press **ENTER** key.
          - Press **ENTER** key AGAIN (Total 2 times).
        - **Reason**: This sequence strictly selects the first matching item without requiring complex DOM selection.

5. **Skills**:
   - Add skills. Click the item in the dropdown if it appears.

6. **Final Review**:
   - Check all acknowledgments.
   - Fill Compliance.
   - Submit.
"""

class RateLimitedLLM:
    def __init__(self, llm):
        self.llm = llm
        self.provider = getattr(llm, 'provider', 'unknown')
        self.model_name = getattr(llm, 'model_name', 'unknown')
        self.total_cost = 0.0
        self.total_tokens = 0
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.token_service = TokenCost(include_cost=True)
        self.start_time = time.time()

    @property
    def model(self):
        return self.model_name
    
    def __getattr__(self, name):
        # Delegate access to the underlying LLM for other attributes
        return getattr(self.llm, name)

    async def ainvoke(self, messages, *args, **kwargs):
        retries = 3
        delay = 60
        for attempt in range(retries):
            try:
                start_call = time.time()
                # Assuming browser-use llm interface uses ainvoke
                result = await self.llm.ainvoke(messages, *args, **kwargs)
                
                # Update and print cumulative tokens and cost if usage info is available
                if hasattr(result, 'usage') and result.usage:
                    u = result.usage
                    step_prompt = getattr(u, 'prompt_tokens', 0)
                    step_completion = getattr(u, 'completion_tokens', 0)
                    step_total = getattr(u, 'total_tokens', 0)

                    self.total_tokens += step_total
                    self.total_prompt_tokens += step_prompt
                    self.total_completion_tokens += step_completion
                    
                    # Calculate cost using TokenCost service
                    step_cost = 0.0
                    try:
                        # We use self.llm.model because that is what LiteLLM/TokenCost expects
                        # ChatGoogleGenerativeAI has .model, ChatOpenRouter has .model_name
                        model_id = getattr(self.llm, 'model', getattr(self.llm, 'model_name', 'unknown'))
                        
                        # Custom tiered pricing for Grok
                        if 'grok' in model_id.lower():
                            # Pricing per 1M tokens
                            price_tier = 128000
                            if step_prompt <= price_tier:
                                input_price = 0.20 / 1000000
                                output_price = 0.50 / 1000000
                            else:
                                input_price = 0.40 / 1000000
                                output_price = 1.00 / 1000000
                            
                            step_cost = (step_prompt * input_price) + (step_completion * output_price)
                        else:
                            cost_calc = await self.token_service.calculate_cost(model_id, u)
                            if cost_calc:
                                step_cost = cost_calc.total_cost
                    except Exception:
                        pass
                    
                    self.total_cost += step_cost
                    
                    elapsed_step = time.time() - start_call
                    total_elapsed = time.time() - self.start_time
                    
                    print(f"\n[Step {self.provider}/{self.model_name}] Tokens: {step_total} (${step_cost:.4f}) | Time: {elapsed_step:.1f}s | Running Total: {self.total_tokens} (${self.total_cost:.4f}) | Total Time: {total_elapsed:.1f}s")
                
                return result
            except Exception as e:
                error_str = str(e).lower()
                if "429" in error_str or "resource_exhausted" in error_str or "quota" in error_str:
                    print(f"\n⚠️ Rate Limit Hit (Attempt {attempt+1}/{retries}). Waiting {delay}s before retry...")
                    print(f"Error details: {e}")
                    await asyncio.sleep(delay)
                else:
                    raise e
        raise Exception("Rate limit retries exhausted.")


from browser_use.llm.openai.like import ChatOpenAILike
from browser_use.llm.views import ChatInvokeCompletion, ChatInvokeUsage
from dataclasses import dataclass, field
from typing import TypeVar
from pydantic import BaseModel as PydanticBaseModel

T = TypeVar('T', bound=PydanticBaseModel)

@dataclass
class GrokChatOpenAI(ChatOpenAILike):
    """
    Wrapper for Grok models via OpenRouter to handle reasoning content structure.
    Extends browser-use's ChatOpenAILike for proper integration.
    """
    reasoning_effort: str = "medium"
    reasoning_models: list = field(default_factory=lambda: ['grok-3', 'grok-4', 'grok-4.1'])

    async def ainvoke(
        self, messages, output_format=None, **kwargs
    ):
        """
        Invoke the model with the given messages.
        Handles Grok's reasoning parameter and strips reasoning from output.
        """
        from browser_use.llm.openai.serializer import OpenAIMessageSerializer
        from openai.types.shared_params.response_format_json_schema import JSONSchema, ResponseFormatJSONSchema
        from browser_use.llm.schema import SchemaOptimizer
        
        sys.stderr.write(f"\n[DEBUG] GrokChatOpenAI.ainvoke called\n")
        
        openai_messages = OpenAIMessageSerializer.serialize_messages(messages)

        try:
            model_params = {}

            if self.temperature is not None:
                model_params['temperature'] = self.temperature

            if self.frequency_penalty is not None:
                model_params['frequency_penalty'] = self.frequency_penalty

            if self.max_completion_tokens is not None:
                model_params['max_completion_tokens'] = self.max_completion_tokens

            if self.top_p is not None:
                model_params['top_p'] = self.top_p

            if self.seed is not None:
                model_params['seed'] = self.seed

            # Add reasoning for Grok models
            if any(m.lower() in str(self.model).lower() for m in self.reasoning_models):
                model_params['extra_body'] = {'reasoning': {'effort': self.reasoning_effort}}
                # Remove temperature for reasoning models
                model_params.pop('temperature', None)
                model_params.pop('frequency_penalty', None)

            if output_format is None:
                # Return string response
                response = await self.get_client().chat.completions.create(
                    model=self.model,
                    messages=openai_messages,
                    **model_params,
                )

                # Process content - strip reasoning if list
                content_out = response.choices[0].message.content or ''
                if isinstance(content_out, list):
                    text_content = ""
                    for block in content_out:
                        if isinstance(block, dict) and block.get('type') == 'text':
                            text_content += block.get('text', '')
                    content_out = text_content

                usage = self._get_usage(response)
                return ChatInvokeCompletion(
                    completion=content_out,
                    usage=usage,
                    stop_reason=response.choices[0].finish_reason if response.choices else None,
                )

            else:
                response_format: JSONSchema = {
                    'name': 'agent_output',
                    'strict': True,
                    'schema': SchemaOptimizer.create_optimized_json_schema(
                        output_format,
                        remove_min_items=self.remove_min_items_from_schema,
                        remove_defaults=self.remove_defaults_from_schema,
                    ),
                }

                if self.dont_force_structured_output:
                    response = await self.get_client().chat.completions.create(
                        model=self.model,
                        messages=openai_messages,
                        **model_params,
                    )
                else:
                    response = await self.get_client().chat.completions.create(
                        model=self.model,
                        messages=openai_messages,
                        response_format=ResponseFormatJSONSchema(json_schema=response_format, type='json_schema'),
                        **model_params,
                    )

                # Process content - strip reasoning if list
                raw_content = response.choices[0].message.content
                if raw_content is None:
                    from browser_use.llm.exceptions import ModelProviderError
                    raise ModelProviderError(
                        message='Failed to parse structured output from model response',
                        status_code=500,
                        model=self.name,
                    )

                if isinstance(raw_content, list):
                    text_content = ""
                    for block in raw_content:
                        if isinstance(block, dict) and block.get('type') == 'text':
                            text_content += block.get('text', '')
                    raw_content = text_content

                usage = self._get_usage(response)
                parsed = output_format.model_validate_json(raw_content)

                return ChatInvokeCompletion(
                    completion=parsed,
                    usage=usage,
                    stop_reason=response.choices[0].finish_reason if response.choices else None,
                )

        except Exception as e:
            sys.stderr.write(f"\n[DEBUG] GrokChatOpenAI.ainvoke error: {e}\n")
            from browser_use.llm.exceptions import ModelProviderError
            raise ModelProviderError(message=str(e), model=self.name) from e


class SaveLinkArgs(BaseModel):
    url: str

@controller.action('Save Job Link', param_model=SaveLinkArgs)
def save_link(params: SaveLinkArgs):
    """Saves a job URL to links.json if it doesn't already exist."""
    file_path = 'links.json'
    data = []
    if os.path.exists(file_path):
        try:
            with open(file_path, 'r') as f:
                data = json.load(f)
        except Exception:
            data = []

    normalized_url = params.url.strip()
    if any(item['url'] == normalized_url for item in data):
        return f"Link already exists in {file_path}: {normalized_url}"

    data.append({
        "url": normalized_url,
        "status": "pending",
        "notes": "Saved by agent",
        "last_attempt": datetime.now().isoformat()
    })

    with open(file_path, 'w') as f:
        json.dump(data, f, indent=2)
    return f"Saved {normalized_url} to {file_path}"

@controller.action('Ask User for MFA Code') # No param_model needed for empty args usually, or use EmptyArgs
def ask_for_mfa():
    """Pauses execution and asks the user to handle MFA in the browser window."""
    input("MFA Triggered! Please handle the MFA in the browser window, then press ENTER here to continue...")
    return "User confirmed MFA is done."

class SaveAccountArgs(BaseModel):
    domain: str

@controller.action('Save Account Info', param_model=SaveAccountArgs)
def save_account_domain(params: SaveAccountArgs):
    """Saves the domain of a successfully created account to accounts.json."""
    file_path = 'accounts.json'
    data = []
    if os.path.exists(file_path):
        try:
            with open(file_path, 'r') as f:
                data = json.load(f)
        except Exception:
            data = []
    
    domain = params.domain.strip()
    if domain not in data:
        data.append(domain)
        with open(file_path, 'w') as f:
            json.dump(data, f, indent=2)
        return f"Saved new account domain: {domain}"
    return f"Account domain already known: {domain}"

async def run_agent(task_description, llm=None, model_name="gemini", use_cdp=False, cdp_port=9222, slow_mode=False, clean_mode=False, link_url=None):
    """Runs a single agent task."""
    print(f"\n--- Starting Task ---")
    print(f"Goal: {task_description[:100]}...")
    
    wait_time = 7.0 if slow_mode else 0.0

    # Initialize Model if not provided or if we need to switch
    if model_name == "deepseek-v3.2":
         api_key = os.getenv("OPENROUTER_API_KEY")
         if not api_key:
            print("Error: OPENROUTER_API_KEY not found in .env for DeepSeek model.")
            return None, None
         llm = ChatOpenAI(
             model='deepseek/deepseek-v3.2', 
             base_url='https://openrouter.ai/api/v1',
             api_key=api_key
         )
    elif model_name == 'grok':
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            print("Error: OPENROUTER_API_KEY not found in .env for Grok model.")
            return None, None
        # Use our browser-use-native GrokChatOpenAI wrapper
        llm = GrokChatOpenAI(
            model='x-ai/grok-4.1-fast',
            base_url='https://openrouter.ai/api/v1',
            api_key=api_key,
            reasoning_effort='medium',
            temperature=0.2
        )
    elif llm is None or model_name == "gemini":
         # Default fallback or explicit gemini
         # Re-import here if needed or assume passed from main
         from browser_use import ChatGoogle
         llm = ChatGoogle(model='gemini-3-flash-preview') # Using flash exp as it's often better/cheaper
    
    # Note: User requested 10s delay
    
    if use_cdp:
        print(f"Connecting to existing Chrome instance on port {cdp_port}... (Wait: {wait_time}s)")
        browser = Browser(
            cdp_url=f'http://127.0.0.1:{cdp_port}',
            is_local=True,
            wait_between_actions=wait_time
        )
    elif clean_mode:
        print(f"Launching FRESH Chrome instance (Clean Mode)... (Wait: {wait_time}s)")
        browser = Browser(
             executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             # No user_data_dir means temp profile
             wait_between_actions=wait_time
        )
    else:
        browser = Browser(
             executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             user_data_dir=os.path.expanduser(r"~\AppData\Local\Google\Chrome\User Data"),
             profile_directory='Default',
             wait_between_actions=wait_time
        )
    
    # Get the rich context (Resume + Bio)
    base_context = job_application_context.get_job_application_context()
    
    # Account Existence Check
    account_status_msg = ""
    if link_url:
        try:
            # Extract domain roughly
            from urllib.parse import urlparse
            domain = urlparse(link_url).netloc
            # Check accounts.json
            if os.path.exists('accounts.json'):
                with open('accounts.json', 'r') as f:
                    known_accounts = json.load(f)
                
                # Check for substring match (e.g. nvidia.wd1.myworkday... matches myworkday?) 
                # Actually, simpler: check if the exact domain is in list, or partial.
                # Let's trust the tool saves the full netloc 'nvidia.wd1.myworkdayjobs.com'.
                if any(acc in domain for acc in known_accounts) or any(domain in acc for acc in known_accounts):
                     account_status_msg = f"\n\n**ACCOUNT STATUS**: You ALREADY have an account on this domain ({domain}). Do NOT try to create one. Go straight to 'Sign In' / 'Log In'."
        except Exception as e:
            print(f"Warning: Account check failed: {e}")

    # Add Credentials Context
    wf_user = os.getenv("WORKFORCE_USER")
    wf_pass = os.getenv("WORKFORCE_PASS")
    wf_pass_2 = os.getenv("WORKFORCE_PASS_2")
    gmail_email = os.getenv("GMAIL")
    
    creds_context = f"""
    CREDENTIALS INFO:
    - Preferred Contact Email (Gmail): {gmail_email}
    
    If you encounter a Workforce or Dayforce login page:
    1. **Primary Login**: Try Username: {wf_user} / Password: {wf_pass}
    2. **Retry / Strong Password**: 
       - If login fails (wrong password), OR 
       - If the site requires a "stronger" password (e.g. specific complexity), 
       - THEN use Password: {wf_pass_2}
    
    RATE LIMITING WARNING:
    - If you see "429 Too Many Requests", "Access Denied", "Under Maintenance", "Site Down", or the page refuses to load, STOP immediately.
    """
    
    # Combine
    full_task = f"{base_context}\n\n{creds_context}{account_status_msg}\n\nCURRENT TASK:\n{task_description}"

    # Wrap LLM with Rate Limiter
    rate_limited_llm = RateLimitedLLM(llm)

    agent = Agent(
        max_steps=150,
        task=full_task,
        llm=rate_limited_llm,
        browser=browser,
        controller=controller,
        # Allow the agent to access the explicit resume file path
        available_file_paths=[r"K:\Self Improvement\Coding\Resume\resume_new.pdf"],
        max_actions_per_step=10
    )

    try:
        history = await agent.run()
        print("Task Completed.")
        
        # COST TRACKING OUTPUT
        # Assuming history is AgentHistoryList
        if hasattr(history, 'usage') and history.usage:
             u = history.usage
             print(f"\n--- Cost Summary ({model_name}) ---")
             print(f"Total Cost: ${u.total_cost:.4f}")
             print(f"Total Tokens: {u.total_tokens}")
             print(f"  - Prompt: {u.total_prompt_tokens}")
             print(f"  - Completion: {u.total_completion_tokens}")
        else:
             print("\n--- Cost Summary ---")
             print("Detailed usage stats not returned by agent history.")
        
        # Final summary for this task
        await rate_limited_llm.token_service.log_usage_summary()
        
        return history, rate_limited_llm
    except Exception as e:
        print(f"Error during execution: {e}")
        return None, None

async def main():
    # Parent parser for global arguments
    parent_parser = argparse.ArgumentParser(add_help=False)
    parent_parser.add_argument("--connect", action="store_true", help="Connect to an existing Chrome instance on port 9222 instead of launching a new one.")
    parent_parser.add_argument("--port", type=int, default=9222, help="Port for Chrome debugging (default: 9222)")
    parent_parser.add_argument("--model", type=str, default="gemini", choices=["gemini", "deepseek", "grok"], help="LLM model to use: gemini, deepseek, grok")
    parent_parser.add_argument("--skip-filters", action="store_true", help="Skip the 'Apply Filters' step (UOttawa only). Use if filters are already set.")
    parent_parser.add_argument("--clean", action="store_true", help="Use a fresh/clean browser profile instead of the user's default profile.")
    parent_parser.add_argument("--slow", action="store_true", help="Enable slow mode (wait 7s between actions). Default is 1s.")

    parser = argparse.ArgumentParser(description="Browser-Use Job Application Suite")
    subparsers = parser.add_subparsers(dest="mode", help="Mode of operation")

    # Mode: UOttawa
    parser_uottawa = subparsers.add_parser("uottawa", parents=[parent_parser], help="Apply to jobs on UOttawa Experiential Learning Platform")
    
    # Mode: UOttawa IndEX
    parser_uottawa_index = subparsers.add_parser("uottawa-index", parents=[parent_parser], help="Scrape job links from UOttawa IndEX board")
    
    # Mode: LinkedIn
    parser_linkedin = subparsers.add_parser("linkedin", parents=[parent_parser], help="Apply to jobs on LinkedIn")
    parser_linkedin.add_argument("--query", type=str, default="Software Engineer", help="Job search query")
    
    # Mode: Google
    parser_google = subparsers.add_parser("google", parents=[parent_parser], help="Search and apply via Google")
    parser_google.add_argument("--query", type=str, default="Software Engineer jobs in Canada", help="Search query")

    # Mode: Link (Single)
    parser_link = subparsers.add_parser("link", parents=[parent_parser], help="Apply to a single job link")
    parser_link.add_argument("url", type=str, help="The URL of the job posting")

    # Mode: Links (Batch)
    parser_links = subparsers.add_parser("links", parents=[parent_parser], help="Apply to a list of links from a JSON file")
    parser_links.add_argument("--file", type=str, default="links.json", help="Path to JSON file containing links (default: links.json)")

    args = parser.parse_args()
    
    # Note: LLM initialization is now handled inside run_agent based on args.model

    if args.mode == "uottawa":
        user = os.getenv("UOTTAWA_USER")
        pwd = os.getenv("UOTTAWA_PASS")
        task = f"""
        1. Go to UOttawa Experiential Learning login page (https://experiential-learning.uottawa.ca/dashboard or search for it).
        2. Log in using username: '{user}' and password: '{pwd}'. If prompted for MFA, use the 'Ask User for MFA Code' tool to pause and wait for the user.
        3. Navigate to the Job Board:
           - Locate and click on **"New Jobs"**.
           - **CRITICAL**: Do NOT click on "IndEX jobs" (ignore it).
           - **CRITICAL**: Do NOT click on "Dashboard" (it simply reloads the page).
           - **IMPORTANT**: DO NOT use the "Search by job title" feature. Use ONLY the "More Filters" button.
        {"" if args.skip_filters else """4. **Apply Filters** (Click 'More Filters' to open the modal):
           - **Program of Study**: 
             - Click the arrow next to 'Engineering' to expand it. 
             - Select 'Software Engineering' and 'Computer Science'. 
             - **CRITICAL**: Selecting these programs will open an OVERLAYING MODAL. 
             - You MUST click the confirmation button (e.g., 'Done', 'Close', or 'Apply') WITHIN that small overlay modal to return to the main filter modal. 
             - If the overlay modal doesn't close automatically, look for an 'X' or click outside of it.
           - **Job Duration**: Select '4 month'.
           - **Work Model**: Select 'On-Site' and 'Hybrid'. (CRITICAL: Ignore 'Remote').
           - **Country**: Select 'Canada'.
           - **Province**: (Wait for it to appear after selecting Country) Select 'Ontario'.
           - **FINAL ACTION**: Ensure you are back on the main filter modal. Click the 'Apply Filters' button at the bottom of the modal to run the search."""}
        5. **Execute Job Search & Application**:
           - Iterate through the results.
           - **WAIT**: After clicking on a job card/title to view details, **wait at least 7 seconds** for the page to update (it is very slow).
           - Check if the job has already been applied to (look for status indicators).
           - **CRITICAL LOCATION CHECK**: For each job, check the location. 
             - **ACCEPT**: Ottawa, Kanata, Nepean.
             - **REJECT**: Toronto, Oakville, Markham, or any other city. skip these.
           - For accepted jobs:
             - **JUST APPLY**: Click the 'Apply' button and any secondary confirmation/apply buttons to complete the process.
             - **NO RESUME**: Do NOT attempt to upload or update a resume for UOttawa.
             - If the 'Apply' button is not visible or it's an external link, use the 'Save Job Link' tool to add it to 'links.txt'.
           - **PAGINATION & STOP CONDITION**: 
             - Continue to the next page of results if available.
             - **STOP** if there are no higher page numbers available beyond the current one, and the 'next' (right arrow) button is grayed out or unclickable. This signifies the end of the job listings.
        """
        # Slow mode enabled for UOttawa
        await run_agent(task, model_name=args.model, use_cdp=args.connect, cdp_port=args.port, slow_mode=args.slow, clean_mode=args.clean)

    elif args.mode == "uottawa-index":
        user = os.getenv("UOTTAWA_USER")
        pwd = os.getenv("UOTTAWA_PASS")
        task = f"""
        1. Go to UOttawa Experiential Learning dashboard (https://experiential-learning.uottawa.ca/dashboard).
        2. Locate and click on **"IndEX jobs"**.
        3. If prompted to sign in, select **"Student"** and log in with username: '{user}' and password: '{pwd}'. Use the 'Ask User for MFA Code' tool if MFA is triggered.
        4. **Apply Filters** (on the left side or filter tab):
           - **Term**: Select '2026 Summer'.
           - **Category**: Select 'Computer Science'. (CRITICAL: Do NOT select Engineering).
           - **Mobility**: Select 'Local'.
           - Click the **"Filter"** button to update results.
        5. **Execute Job Scraper**:
           - Iterate through the results page by page.
           - **WAIT**: After clicking on a job card/title to view details, **wait at least 7 seconds** for the page to update.
           - **ACTION**: Use the 'Save Job Link' tool to save the URL of the job to 'links.json'. 
           - **CRITICAL**: Do NOT click any 'Apply' or confirmation buttons. This mode is for SCRAPING ONLY.
           - **PAGINATION & STOP CONDITION**: 
             - Move to the next page if available.
             - **STOP** if there are no higher page numbers and the 'next' (right arrow) button is grayed out.
        """
        await run_agent(task, model_name=args.model, use_cdp=args.connect, cdp_port=args.port, slow_mode=args.slow, clean_mode=args.clean)

    elif args.mode == "linkedin":
        user = os.getenv("LINKEDIN_USER")
        pwd = os.getenv("LINKEDIN_PASS")
        task = f"""
        1. Go to www.linkedin.com.
        2. Check if logged in. If not, log in with user: '{user}' and password: '{pwd}'.
        3. Search for jobs matching: "{args.query}".
        4. Filter for 'Easy Apply' if possible.
        5. Attempt to apply to the first few results using provided Resume and Bio.
        """
        await run_agent(task, model_name=args.model, use_cdp=args.connect, cdp_port=args.port, slow_mode=args.slow, clean_mode=args.clean)

    elif args.mode == "google":
        task = f"""
        1. Go to google.com.
        2. Search for "{args.query}".
        3. Identify job listings (e.g., Google Jobs widget or individual company career pages).
        4. Visit 3 interesting job posts and attempt to find the 'Apply' button.
        5. If a simple form is found, try to fill it.
        """
        await run_agent(task, model_name=args.model, use_cdp=args.connect, cdp_port=args.port, slow_mode=True, clean_mode=args.clean)

    elif args.mode == "link":
        print(f"Processing single link: {args.url}")
        if "myworkdayjobs.com" in args.url:
             task = WORKDAY_APPLICATION_TASK.format(link=args.url)
             print("Using WORKDAY specific prompt.")
        else:
             task = SHARED_APPLICATION_TASK_TEMPLATE.format(link=args.url)
        await run_agent(task, model_name=args.model, use_cdp=args.connect, cdp_port=args.port, slow_mode=args.slow, clean_mode=args.clean, link_url=args.url)

    elif args.mode == "links":
        if not os.path.exists(args.file):
            print(f"File not found: {args.file}")
            return
        
        try:
            with open(args.file, 'r') as f:
                links_data = json.load(f)
        except Exception as e:
            print(f"Error reading JSON: {e}")
            return
        
        global_total_tokens = 0
        global_total_cost = 0.0
        
        for item in links_data:
            status = item.get('status')
            if status in ['completed', 'failed']:
                print(f"Skipping already {status}: {item['url']}")
                continue

            print(f"Processing link: {item['url']}")
            
            # Select Template
            if "myworkdayjobs.com" in item['url']:
                task = WORKDAY_APPLICATION_TASK.format(link=item['url'])
                print("Using WORKDAY specific prompt.")
            else:
                task = SHARED_APPLICATION_TASK_TEMPLATE.format(link=item['url'])
                print("Using GENERAL specific prompt.")
            
            history, llm_wrapper = await run_agent(task, model_name=args.model, use_cdp=args.connect, cdp_port=args.port, slow_mode=args.slow, clean_mode=args.clean, link_url=item['url'])
            
            # Accumulate global stats
            global_total_tokens += llm_wrapper.total_tokens

            global_total_cost += llm_wrapper.total_cost
            
            # Record result
            item['last_attempt'] = datetime.now().isoformat()
            if history:
                # Basic heuristic for success based on final result
                last_result = history.final_result() if hasattr(history, 'final_result') else str(history)
                # STRICT SUCCESS DETECTION: require definitive "submitted" confirmation
                item['status'] = 'completed' if any(kw in last_result.lower() for kw in ['submitted', 'thank you for applying', 'application received']) else 'failed'
                item['notes'] = last_result[:200] # Cap notes size
            else:
                item['status'] = 'failed'
                item['notes'] = "Agent execution failed."

            # Save progress after each link
            with open(args.file, 'w') as f:
                json.dump(links_data, f, indent=2)

        print(f"\n{'='*50}")
        print(f"BATCH RUN COMPLETE")
        print(f"Total Tokens Used: {global_total_tokens}")
        print(f"Total Estimated Cost: ${global_total_cost:.4f}")
        print(f"{'='*50}\n")
    
    else:
        parser.print_help()

if __name__ == "__main__":
    asyncio.run(main())
