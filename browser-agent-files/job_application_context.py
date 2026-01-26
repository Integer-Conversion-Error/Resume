
import os
from pathlib import Path

def get_project_root():
    return Path(__file__).parent.parent

def get_resume_path():
    """Returns the absolute path to the PDF resume."""
    return get_project_root() / "resume_new.pdf"

def read_file_robust(path):
    """Reads a file trying multiple encodings."""
    if not path.exists():
        return None
    
    encodings = ["utf-8", "utf-8-sig", "utf-16", "latin-1"]
    for enc in encodings:
        try:
            return path.read_text(encoding=enc)
        except UnicodeError:
            continue
            
    return f"[Error: Could not read file {path.name} with standard encodings]"

def get_resume_text():
    """Reads the TOON resume for a token-efficient system context."""
    # Check for TOON file first
    toon_path = Path(__file__).parent / "resume.toon"
    content = read_file_robust(toon_path)
    if content:
        return content

    # Fallback to JSON
    json_path = get_project_root() / "resume.json"
    content = read_file_robust(json_path)
    return content if content else "Resume text not available."

def get_bio_text():
    """Reads the bio.txt file."""
    bio_path = Path(__file__).parent / "bio.txt"
    content = read_file_robust(bio_path)
    return content if content else ""

def get_job_application_context():
    """Constructs the full system instructions for job applications."""
    resume_content = get_resume_text()
    bio_content = get_bio_text()
    
    context = f"""
    You are an AI agent helping me apply for jobs.
    
    Here is my Resume (in dense TOON format):
    {resume_content}
    
    Here is additional context about me (Bio/Equity Info):
    {bio_content}
    
    Instructions:
    1. specific info should always be extracted from the provided resume and bio.
    2. If a field is required but you cannot find the info, rely on reasonable defaults or ask (if interactive), but try to infer from context.
    3. For employment equity, use the bio section.
    4. For uploading the resume, the file path is: {get_resume_path()}
    5. You are empowered to check off all mandatory or assessment markers/checkboxes in job descriptions to ensure the application proceeds smoothly.
    """
    return context
