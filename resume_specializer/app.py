import streamlit as st
import os
import base64
import subprocess
from job_manager import JobManager
from resume_processor import ResumeProcessor
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# --- Configuration ---
st.set_page_config(page_title="Resume Specializer", layout="wide")
st.title("Resume Specializer App")

# --- Helper Functions ---
def compile_latex(tex_path):
    output_dir = os.path.dirname(tex_path)
    if not output_dir:
        output_dir = "."
        
    # -interaction=nonstopmode to avoid hanging
    cmd = ["pdflatex", "-interaction=nonstopmode", "-output-directory", output_dir, tex_path]
    try:
        # Capture output for debugging
        result = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        pdf_path = tex_path.replace(".tex", ".pdf")
        if os.path.exists(pdf_path):
            return pdf_path
    except subprocess.CalledProcessError as e:
        st.error("LaTeX Compilation Failed")
        # Show stdout which contains LaTeX errors
        st.code(e.stdout.decode('latin-1'), language='text') 
    return None

def get_base64_pdf(pdf_path):
    with open(pdf_path, "rb") as f:
        data = f.read()
    return base64.b64encode(data).decode('utf-8')

def generate_resume_version(job_id, job_desc, version="1page", feedback=None):
    """
    Helper to generate and compile a specific version of the resume.
    """
    resume_path = "/root/Projects/Resume/master_resume.tex"
    if not os.path.exists(resume_path):
        resume_path = "/root/Projects/Resume/resume.tex"
    
    if not os.path.exists(resume_path):
        st.error("master_resume.tex not found!")
        return False

    with open(resume_path, "r") as f:
        base_content = f.read()
    
    processor = ResumeProcessor(base_content)
    
    # Determine max pages
    max_pages = 1 if version == "1page" else 2
    
    if use_ai:
        api_key = gemini_api_key or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            st.error("Missing Gemini API Key!")
            return False
        
        with st.spinner(f"Generating {version} resume..."):
            spec_content = processor.specialize_with_gemini(
                api_key, model_name, job_desc, max_pages=max_pages, feedback=feedback
            )
            tex_path = db.save_specialized_resume(job_id, spec_content, version=version)
            pdf_path = compile_latex(tex_path)
            
            if pdf_path:
                return True
            else:
                st.warning(f"{version} generated, but compilation failed.")
                return False
    else:
        # Fallback
        spec_content = processor.specialize(job_desc)
        tex_path = db.save_specialized_resume(job_id, spec_content, version=version)
        compile_latex(tex_path)
        return True

# Initialize DB
db = JobManager()

# --- Master Resume View ---
with st.expander("📄 View Master Resume State"):
    master_resume_path = "/root/Projects/Resume/master_resume.tex"
    master_pdf_path = master_resume_path.replace(".tex", ".pdf")
    
    if os.path.exists(master_resume_path):
        if st.button("Compile Master Resume"):
            with st.spinner("Compiling Master Resume..."):
                compile_latex(master_resume_path)
                st.rerun()

        if os.path.exists(master_pdf_path):
            b64_pdf = get_base64_pdf(master_pdf_path)
            pdf_display = f'<iframe src="data:application/pdf;base64,{b64_pdf}" width="100%" height="1500" type="application/pdf"></iframe>'
            st.markdown(pdf_display, unsafe_allow_html=True)
        else:
            st.info("Master PDF not found. Click compile to generate.")
            with open(master_resume_path, "r") as f:
                st.text_area("Master Resume Content (LaTeX)", f.read(), height=300, disabled=True, label_visibility="collapsed")
    else:
        st.error(f"Master resume not found at {master_resume_path}")

# --- Configuration (Hardcoded) ---
use_ai = True
model_name = "gemini-3-pro-preview"
gemini_api_key = os.getenv("GEMINI_API_KEY")

if not gemini_api_key:
    st.error("⚠️ GEMINI_API_KEY missing from .env file!")


# --- Main Interface ---

# 1. Add New Job Section
with st.expander("➕ Add New Job Description", expanded=False):
    with st.form("add_job_form"):
        c1, c2 = st.columns(2)
        title = c1.text_input("Job Title")
        company = c2.text_input("Company")
        link = st.text_input("Job Posting URL")
        desc = st.text_area("Job Description / Raw Text", height=150)
        submitted = st.form_submit_button("Save Job")
        
        if submitted:
            if title and company:
                new_id = db.add_job(title, company, desc, link=link, status="Saved")
                st.success(f"Job saved! Generating resumes...")
                
                # Auto-generate both versions
                generate_resume_version(new_id, desc, "1page")
                generate_resume_version(new_id, desc, "2page")
                
                st.success("Resumes generated!")
                st.rerun()
            else:
                st.error("Title and Company are required.")

st.markdown("---")
st.subheader("My Jobs")

jobs = db.get_jobs()
if not jobs:
    st.info("No jobs added yet. Add one above!")
else:
    # 2. Job Cards Loop
    for job in jobs:
        # job structure: (id, title, company, description, created_at, status, link)
        jid, jtitle, jcompany, jdesc, jdate, jstatus, jlink = job
        
        # Card Container
        with st.container(border=True):
            # Row Layout
            col_info, col_status, col_action, col_del = st.columns([3, 2, 2, 0.5])
            
            with col_info:
                st.markdown(f"**{jtitle}**")
                st.caption(f"{jcompany}")
                if jlink:
                    st.markdown(f"[{jlink}]({jlink})")
            
            with col_status:
                # Status Dropdown
                status_options = ["Saved", "Applied", "Interviewing", "Offer", "Rejected", "Ghosted"]
                try:
                    current_index = status_options.index(jstatus)
                except ValueError:
                    current_index = 0
                
                new_status = st.selectbox(
                    "Status", 
                    status_options, 
                    index=current_index, 
                    key=f"status_{jid}", 
                    label_visibility="collapsed"
                )
                
                # Update DB if changed
                if new_status != jstatus:
                    db.update_job_status(jid, new_status)
                    st.toast(f"Updated status to {new_status}")
                    # No rerun needed if we accept eventual consistency, 
                    # but for instant UI reflect we might want it. 
                    # Streamlit reruns on interaction anyway.

            with col_action:
                # "Specialize" Action
                # We use a toggle button or expander concept. 
                # Let's use a button to toggle session state for viewing this resume?
                # Actually, an Expander is easiest "in-place" solution.
                pass # Handled below
            
            with col_del:
                if st.button("🗑️", key=f"del_{jid}", help="Delete Job"):
                    db.delete_job(jid)
                    st.rerun()

            # --- Expanded Content Area ---
            with st.expander("resume & details"):
                # Job Description Snippet
                st.caption("Job Description Snippet:")
                st.text(jdesc[:300] + "..." if len(jdesc) > 300 else jdesc)
                
                st.markdown("---")
                
                # Version Selector
                c_ver, c_regen = st.columns([1, 2])
                with c_ver:
                    version = st.radio("Version", ["1page", "2page"], horizontal=True, key=f"v_{jid}")
                
                # Fetch existing
                existing_resume = db.get_specialized_resume(jid, version=version)
                
                with c_regen:
                    feedback = st.text_input("Feedback (Optional)", key=f"fb_{jid}", placeholder="e.g. 'Emphasize Python'")
                    if st.button(f"Regenerate ({version})", key=f"gen_{jid}"):
                        if generate_resume_version(jid, jdesc, version, feedback):
                            st.rerun()

                # Preview & Download
                if existing_resume:
                    tex_path = db.get_specialized_resume_path(jid, version=version)
                    pdf_path = tex_path.replace(".tex", ".pdf")
                    
                    if os.path.exists(pdf_path):
                        c_down, c_view = st.columns([1, 4])
                        with c_down:
                             with open(pdf_path, "rb") as f:
                                pdf_data = f.read()
                             st.download_button("Download PDF", pdf_data, file_name=f"resume_{jid}_{version}.pdf", mime="application/pdf", key=f"dl_{jid}")
                        
                        with c_view:
                            # Iframe preview
                            b64_pdf = get_base64_pdf(pdf_path)
                            pdf_display = f'<iframe src="data:application/pdf;base64,{b64_pdf}" width="100%" height="1000" type="application/pdf"></iframe>'
                            st.markdown(pdf_display, unsafe_allow_html=True)
                    else:
                        st.warning("PDF missing. Try graduating/regenerating.")
                        st.text_area("LaTeX Source", existing_resume, height=200, key=f"src_{jid}")

