import re

class ResumeProcessor:
    def __init__(self, latex_content):
        self.content = latex_content
        # Common tech keywords to look for if not provided
        self.default_keywords = [
            "Python", "Java", "C++", "JavaScript", "TypeScript", "React", "Node.js", "SQL", "AWS", "Docker",
            "Kubernetes", "Linux", "Git", "Agile", "Scrum", "Machine Learning", "AI", "Data Analysis",
            "Embedded", "Verilog", "FPGA", "Qt", "Flask", "Django", "FastAPI", "Terraform", "Azure", "GCP",
            "Computer Vision", "NLP", "LLM", "RAG", "SolidWorks", "PCB", "Hardware", "Networking"
        ]

    def _extract_section(self, section_name):
        """
        Extracts a section block from \section*{Name} to the next \section or end of file.
        Returns start_index, end_index, content.
        """
        # Case insensitive match for section name
        pattern = re.compile(r'\\section\*?\{' + re.escape(section_name) + r'\}(.*?)(?=\\section\*?\{|\Z)', re.DOTALL | re.IGNORECASE)
        match = pattern.search(self.content)
        if match:
            return match.start(1), match.end(1), match.group(1)
        return None, None, None

    def _split_entries(self, section_content):
        """
        Splits a section content into individual entries.
        Assumes entries start with \noindent\textbf
        """
        # We split by looking ahead for \noindent\textbf
        # The first part might be empty or preamble text
        parts = re.split(r'(?=\\noindent\\textbf)', section_content)
        entries = [p for p in parts if p.strip()] 
        return entries

    def _score_text(self, text, keywords):
        """
        Scores text based on keyword presence.
        """
        score = 0
        text_lower = text.lower()
        for kw in keywords:
            if kw.lower() in text_lower:
                score += 1
        return score

    def _extract_keywords_from_jd(self, jd_text):
        """
        Basic keyword extraction from JD. 
        In a real app, use NLP. Here, check against a known list + capitalized words.
        """
        found = set()
        # check against default list
        for kw in self.default_keywords:
            if kw.lower() in jd_text.lower():
                found.add(kw)
        return list(found)

    def specialize(self, job_description_text):
        """
        Main method to produce a specialized resume.
        """
        keywords = self._extract_keywords_from_jd(job_description_text)
        
        # 1. Reorder Skills (keep all, just prioritize)
        current_content = self.reorder_skills(keywords)
        self.content = current_content # Update internal state

        # 2. Filter Experience
        # We will keep all entries that have at least 1 keyword match, 
        # OR if none match, keep the most recent ones (top 2-3).
        self._filter_section("Relevant Experience", keywords, min_keep=2)

        # 3. Filter Projects
        self._filter_section("Projects", keywords, min_keep=2)

        return self.content

    def _filter_section(self, section_name, keywords, min_keep=2):
        start, end, content = self._extract_section(section_name)
        if not content:
            return

        entries = self._split_entries(content)
        if not entries:
            return

        scored_entries = []
        for entry in entries:
            score = self._score_text(entry, keywords)
            scored_entries.append((score, entry))

        # Strategy: Mark entries to keep
        keep_indices = []
        
        # If we have keywords, keep anything with score > 0
        if keywords:
            for i, (score, _) in enumerate(scored_entries):
                if score > 0:
                    keep_indices.append(i)
        
        # Ensure we meet min_keep by adding strictly the first few items (most recent) if not enough selected
        if len(keep_indices) < min_keep:
            for i in range(len(entries)):
                if i not in keep_indices:
                    keep_indices.append(i)
                if len(keep_indices) >= min_keep:
                    break
        
        # Sort indices to preserve original order (Reverse Chronological usually)
        keep_indices.sort()
        
        final_entries = [entries[i] for i in keep_indices]
        new_section_body = "\n" + "\n".join(final_entries) + "\n"
        
        # Re-search to be safe and replace
        s, e, _ = self._extract_section(section_name)
        if s is not None:
             self.content = self.content[:s] + new_section_body + self.content[e:]

    def reorder_skills(self, keywords):
        """
        Reorders the Technical Skills items based on keyword matching.
        """
        start, end, section_content = self._extract_section("Technical Skills")
        if not section_content:
            return self.content

        list_pattern = re.compile(r'(\\begin\{compactitem\})(.*?)(\\end\{compactitem\})', re.DOTALL)
        list_match = list_pattern.search(section_content)
        
        if not list_match:
            return self.content

        list_start = list_match.start(2)
        list_end = list_match.end(2)
        list_body = list_match.group(2)
        
        items = re.split(r'(?=\\item)', list_body)
        items = [i for i in items if i.strip()]

        priority_items = []
        normal_items = []

        for item in items:
            is_match = False
            for kw in keywords:
                if kw.lower() in item.lower():
                    is_match = True
                    break
            
            if is_match:
                priority_items.append(item)
            else:
                normal_items.append(item)
        
        new_list_body = "\n".join(priority_items + normal_items)
        new_section_content = section_content[:list_start] + new_list_body + section_content[list_end:]
        new_content = self.content[:start] + new_section_content + self.content[end:]
        return new_content
    
    def _clean_response(self, text):
        if text.startswith("```latex"):
            text = text.replace("```latex", "", 1)
        elif text.startswith("```tex"):
            text = text.replace("```tex", "", 1)
        elif text.startswith("```"):
            text = text.replace("```", "", 1)
        if text.endswith("```"):
            text = text[:-3]
        
        text = text.strip()
        
        # Ensure it starts with documentclass if possible, sometimes AI puts "Here is the code:"
        # We search for the first occurrence of \documentclass
        import re
        match = re.search(r'(\\documentclass.*)', text, re.DOTALL)
        if match:
            text = match.group(1)
            
        return text

    def _compile_temp(self, latex_content):
        import tempfile
        import subprocess
        import os
        
        with tempfile.TemporaryDirectory() as temp_dir:
            tex_path = os.path.join(temp_dir, "temp.tex")
            with open(tex_path, "w") as f:
                f.write(latex_content)
            
            # Compile
            cmd = ["pdflatex", "-interaction=nonstopmode", "-output-directory", temp_dir, tex_path]
            try:
                subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                pdf_path = os.path.join(temp_dir, "temp.pdf")
                if os.path.exists(pdf_path):
                    # Copy to a persistent temp location or just return bytes? 
                    # We only need it for counting pages right now. A persistent path is risky if dir is deleted.
                    # We will return the page count directly here to avoid path issues? 
                    # actually the helper is _compile_temp, returning path. 
                    # But the file deletes when context exits.
                    # So we should count pages INSIDE this context or move logic to a helper that does both.
                    return None
            except:
                pass
        return None

    def _check_page_count(self, latex_content):
        import tempfile
        import subprocess
        import os
        from pypdf import PdfReader
        
        with tempfile.TemporaryDirectory() as temp_dir:
            tex_path = os.path.join(temp_dir, "temp.tex")
            with open(tex_path, "w") as f:
                f.write(latex_content)
            
            cmd = ["pdflatex", "-interaction=nonstopmode", "-output-directory", temp_dir, tex_path]
            try:
                subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                pdf_path = os.path.join(temp_dir, "temp.pdf")
                if os.path.exists(pdf_path):
                    reader = PdfReader(pdf_path)
                    return len(reader.pages)
            except Exception as e:
                # If compilation fails, we can't count pages.
                return 0
        return 0

    def specialize_with_gemini(self, api_key, model_name, job_description_text, max_pages=None, feedback=None):
        """
        Uses Gemini API to rewrite and tailor the resume.
        Now supports iterative page limit enforcement.
        """
        import google.generativeai as genai
        
        genai.configure(api_key=api_key)
        
        if not model_name:
            model_name = "gemini-1.5-pro"
            
        generation_config = {
            "temperature": 0.2,
            "top_p": 0.95,
            "top_k": 64,
            "max_output_tokens": 8192,
        }
        
        model = genai.GenerativeModel(
            model_name=model_name,
            generation_config=generation_config,
        )

        constraints = ""
        if max_pages:
            constraints += f"CRITICAL CONSTRAINT: The final output MUST strictly fit on {max_pages} page(s) when compiled. Be concise."
        
        if feedback:
            constraints += f"\n           - USER FEEDBACK: {feedback}"

        prompt = f"""
        You are an expert Resume Writer and LaTeX Specialist.
        
        TASK:
        Take the provided Master Latex Resume and the Job Description (JD).
        Create a tailored, specialized resume in LaTeX format.
        
        INSTRUCTIONS:
        1. Parse the Master Resume to understand the user's full history.
        2. Analyze the Job Description to identify key skills, technologies, and qualifications required.
        3. SELECT CONTENT:
           - Select the most relevant experience and projects.
           - {constraints}
        4. TAILOR CONTENT:
           - You MAY rewrite the bullet points.
           - Prioritize quantifiable achievements.
        5. TECHNICAL SKILLS:
           - Update/Reorder Technical Skills.
        6. STRUCTURE:
           - Output COMPLETE LaTeX code.
           - PRESERVE preamble and header.
           - Ensure the code compiles.
           
        MASTER RESUME LATEX:
        {self.content}
        
        TARGET JOB DESCRIPTION:
        {job_description_text}
        
        OUTPUT:
        """
        
        chat = model.start_chat(history=[])
        
        try:
            response = chat.send_message(prompt)
            text = self._clean_response(response.text)
            
            if not max_pages:
                return text
                
            # Iterative Page Limit Check
            max_retries = 3
            for i in range(max_retries):
                pages = self._check_page_count(text)
                
                if pages == 0:
                    # Compilation failed. Ask AI to fix? Or just return and let user see error?
                    # Let's try to fix blindly once if we want, or just return.
                    # Returning let's the user see the LaTeX error in UI which is valuable.
                    return text
                    
                if pages <= max_pages:
                    return text
                
                # Feedback Loop
                feedback = f"The generated resume is {pages} pages long. It MUST be at most {max_pages} pages. Please shorten it by removing the least relevant item or condensation. Return the FULL LaTeX code again."
                response = chat.send_message(feedback)
                text = self._clean_response(response.text)
            
            return text
            
        except Exception as e:
            return f"% Error generating resume with Gemini: {str(e)}\n\n{self.content}"

