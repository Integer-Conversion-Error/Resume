
import os

content = f"""GOOGLE_API_KEY={os.getenv('GOOGLE_API_KEY')}

# Credentials
GMAIL={os.getenv('GMAIL')}

# LinkedIn
LINKEDIN_USER={os.getenv('LINKEDIN_USER')}
LINKEDIN_PASS={os.getenv('LINKEDIN_PASS')}

# UOttawa
UOTTAWA_USER={os.getenv('UOTTAWA_USER')}
UOTTAWA_PASS={os.getenv('UOTTAWA_PASS')}

# Workforce / Dayforce
WORKFORCE_USER=${{GMAIL}}
WORKFORCE_PASS={os.getenv('WORKFORCE_PASS')}
"""

path = r"k:\Self Improvement\Coding\Resume\browser-use\.env"

with open(path, "w", encoding="utf-8") as f:
    f.write(content)

print(f"Written .env to {path} with UTF-8")
