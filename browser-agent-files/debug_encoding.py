
import os
from pathlib import Path

files = [".env", "bio.txt", "../resume_new.tex", "../resume_new.pdf"]

def check_encoding(path):
    p = Path(path)
    if not p.exists():
        print(f"{path}: NOT FOUND")
        return

    try:
        content = p.read_bytes()
        print(f"{path}: Length {len(content)}")
        
        # Check for BOM
        if content.startswith(b'\xff\xfe'):
            print(f"{path}: DETECTED UTF-16 LE BOM")
        elif content.startswith(b'\xfe\xff'):
            print(f"{path}: DETECTED UTF-16 BE BOM")
        elif content.startswith(b'\xef\xbb\xbf'):
            print(f"{path}: DETECTED UTF-8 BOM")
        else:
            print(f"{path}: No BOM detected.")
            
        # Try to decode utf-8
        try:
            content.decode('utf-8')
            print(f"{path}: Valid UTF-8")
        except UnicodeDecodeError:
            print(f"{path}: INVALID UTF-8")

    except Exception as e:
        print(f"{path}: Error {e}")

if __name__ == "__main__":
    print("Checking files...")
    for f in files:
        check_encoding(os.path.join(os.path.dirname(__file__), f))
