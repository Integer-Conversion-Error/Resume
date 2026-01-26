import json
import os

def convert():
    txt_path = 'links.txt'
    json_path = 'links.json'
    
    if not os.path.exists(txt_path):
        print(f"Error: {txt_path} not found.")
        return

    with open(txt_path, 'r') as f:
        links = [line.strip() for line in f if line.strip()]

    # Deduplicate while preserving order
    unique_links = []
    seen = set()
    for l in links:
        if l not in seen:
            unique_links.append(l)
            seen.add(l)

    data = [
        {
            "url": link,
            "status": "pending",
            "notes": "",
            "last_attempt": None
        }
        for link in unique_links
    ]

    with open(json_path, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"Successfully converted {len(data)} links to {json_path}")

if __name__ == "__main__":
    convert()
