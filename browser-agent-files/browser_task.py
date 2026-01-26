
import asyncio
import os
import argparse
from browser_use import Agent, Browser
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

async def main():
    parser = argparse.ArgumentParser(description="Run a browser automation task.")
    parser.add_argument("task", type=str, help="The task description for the agent.")
    parser.add_argument("--chrome-path", type=str, help="Path to Chrome executable", default=r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    parser.add_argument("--user-data-dir", type=str, help="Path to Chrome user data directory", default=os.path.expanduser(r"~\AppData\Local\Google\Chrome\User Data"))
    args = parser.parse_args()

    # Get API key
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        print("Error: GOOGLE_API_KEY environment variable not set.")
        return

    # Initialize the model
    llm = ChatGoogleGenerativeAI(model='gemini-3-flash-preview', google_api_key=api_key)

    # Check if paths exist to avoid errors if Chrome isn't installed in default location
    if not os.path.exists(args.chrome_path):
        print(f"Warning: Chrome executable not found at {args.chrome_path}. Running with default browser setup.")
        browser = Browser()
    else:
        print(f"Using Chrome at: {args.chrome_path}")
        print(f"User Data Dir: {args.user_data_dir}")
        print("IMPORTANT: Ensure all Chrome instances are CLOSED before proceeding, or this will fail.")
        
        # Initialize browser with existing profile
        browser = Browser(
            executable_path=args.chrome_path,
            user_data_dir=args.user_data_dir,
            profile_directory='Default', # Use 'Default' or allow user to specify
        )

    # Create agent with the model
    agent = Agent(
        task=args.task,
        llm=llm,
        browser=browser
    )

    print(f"Running task: {args.task}")
    try:
        history = await agent.run()
        print("\nTask Completed.")
        print(history.final_result())
    except Exception as e:
        print(f"An error occurred: {e}")
        print("Tip: If you saw a browser connection error, make sure all Chrome instances are closed.")

if __name__ == "__main__":
    asyncio.run(main())
