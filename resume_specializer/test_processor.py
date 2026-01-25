from resume_processor import ResumeProcessor

def test_reorder():
    with open("../resume.tex", "r") as f:
        content = f.read()

    print("--- Original Section Extract ---")
    p = ResumeProcessor(content)
    _, _, section = p._extract_section("Technical Skills")
    print(section[:200] + "...") # Print first 200 chars

    print("\n--- Reordering with keywords ['Embedded', 'C++'] ---")
    new_content = p.reorder_skills(["Embedded", "C++"])
    p2 = ResumeProcessor(new_content)
    _, _, new_section = p2._extract_section("Technical Skills")
    
    print(new_section[:300] + "...") 

if __name__ == "__main__":
    test_reorder()
