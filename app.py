
import streamlit as st
import json
import os
import re
import hashlib
from datetime import datetime
os.environ["OPENAI_API_KEY"] = "Write Your OPENAI API KEY HERE"
try:
    import openai
    OPENAI_INSTALLED = True
except Exception:
    OPENAI_INSTALLED = False
DATA_DIR = "data"
DATA_FILE = os.path.join(DATA_DIR, "candidates.json")
END_KEYWORDS = {"exit", "quit", "bye", "end"}

os.makedirs(DATA_DIR, exist_ok=True)

def load_candidates():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []

def save_candidate_record(record):
    all_rec = load_candidates()
    all_rec.append(record)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(all_rec, f, indent=2, ensure_ascii=False)

def anonymize_email(email: str) -> str:
    """Simple anonymization: return first 2 chars + sha1 hash suffix."""
    try:
        prefix = email.split("@")[0][:2]
        h = hashlib.sha1(email.encode()).hexdigest()[:10]
        domain = email.split("@")[1] if "@" in email else "hidden"
        return f"{prefix}***{h}@{domain}"
    except Exception:
        return "redacted"

def valid_email(email: str) -> bool:
    return bool(re.match(r"[^@]+@[^@]+\.[^@]+", email))

def valid_phone(phone: str) -> bool:
    digits = re.sub(r"\D", "", phone)
    return 7 <= len(digits) <= 15


SYSTEM_PROMPT = """
You are TalentScout Assistant — a concise, professional hiring screening chatbot.
Task:
1) Gather candidate info when requested.
2) When given a tech stack, produce 3-5 technical screening questions per technology.
3) Questions should be short, unambiguous, cover theory and practical scenarios, and be tailored by experience level.
4) Do not ask for or store sensitive data beyond the required fields (name, email, phone).
5) If asked to end the conversation or when end keywords are received, gracefully conclude and tell next steps.
Output format when generating questions (JSON):
{
  "questions": [
    {"technology": "Python", "questions": ["q1", "q2", ...]},
    ...
  ]
}
"""

USER_PROMPT_TEMPLATE = """
Candidate declared tech stack: {tech_stack}
Years of experience: {years_experience}
Desired position: {position}
Complexity level: {level}           # one of: beginner, intermediate, senior
Instruction: For each technology listed (comma separated), return 3-5 targeted technical screening questions appropriate to the complexity level.
Return only valid JSON matching the schema described in the system prompt.
"""



def call_openai_generate(prompt_text: str, model: str = "gpt-3.5-turbo", max_tokens=600):
    if not OPENAI_INSTALLED:
        raise RuntimeError("openai package not installed")

    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("OPENAI_API_KEY not provided in environment")

    # Set the API key globally
    openai.api_key = key

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt_text},
    ]

    resp = openai.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=max_tokens,
        temperature=0.2
    )

    return resp.choices[0].message.content.strip()




def fallback_generate_questions(techs, level="intermediate"):
    """
    Deterministic fallback generator (no external model).
    Produces 3 sample q's for each technology (can expand). Safe for local offline runs.
    """
    base_questions = {
        "explain": "Explain the core concept of {tech} and a common use-case.",
        "practical": "Describe a practical example where you used {tech} to solve a problem; what pitfalls did you face?",
        "debug": "Given a common bug in {tech}, what steps would you take to diagnose and fix it?",
        "design": "How would you design an application/component using {tech} that needs to scale to production?",
        "optimization": "How can you optimize performance when using {tech} in a high-load scenario?"
    }
    out = []
    for t in techs:
        t_clean = t.strip()
        qlist = []
        
        if level == "beginner":
            picks = ["explain", "practical", "debug"]
        elif level == "senior":
            picks = ["design", "optimization", "practical", "debug"]
        else:
            picks = ["explain", "practical", "design"]
        for p in picks:
            qlist.append(base_questions[p].format(tech=t_clean))
        out.append({"technology": t_clean, "questions": qlist})
    return {"questions": out}

def generate_questions_via_llm(tech_stack_text, years_experience, position, level="intermediate"):
    """
    Attempt OpenAI first; if it fails, automatically use local fallback.
    Returns a dict with the schema: {"questions": [...]}
    """
    techs = [t.strip() for t in re.split(r"[,\n;]+", tech_stack_text) if t.strip()]
    if not techs:
        return {"questions": []}

    prompt = USER_PROMPT_TEMPLATE.format(
        tech_stack=", ".join(techs),
        years_experience=years_experience,
        position=position,
        level=level
    )

    # Try OpenAI first
    if OPENAI_INSTALLED and os.environ.get("OPENAI_API_KEY"):
        try:
            raw = call_openai_generate(prompt)
            m = re.search(r"(\{.*\})", raw, re.DOTALL)
            jtext = m.group(1) if m else raw
            return json.loads(jtext)
        except Exception as e:
            st.warning(f"OpenAI call failed or not configured; switching to local fallback. ({e})")

    # Always fallback if OpenAI fails or not installed
    return fallback_generate_questions(techs, level=level)


   



st.set_page_config(page_title="TalentScout — Hiring Assistant", layout="centered")
st.title("🤖 TalentScout — Hiring Assistant")
st.markdown("I’ll do initial screening: collect your details, and generate tailored technical questions based on your tech stack.")

# Initialize session state
for key in ["chat_history", "last_generation", "candidate_saved", "interview_started", 
            "current_question", "qa_history", "tech_stack", "level"]:
    if key not in st.session_state:
        st.session_state[key] = [] if "chat_history" in key or "qa_history" in key else None if key in ["current_question", "last_generation"] else False

# --- Candidate Form ---
with st.form("candidate_form"):
    st.header("Candidate Information")
    full_name = st.text_input("Full name", placeholder="First Last")
    email = st.text_input("Email")
    phone = st.text_input("Phone number")
    years = st.number_input("Years of experience", min_value=0, max_value=60, value=1)
    desired_positions = st.text_input("Desired position(s)", placeholder="Backend Developer, Data Engineer ...")
    location = st.text_input("Current location (City, Country)")
    st.markdown("**Tech Stack** — list programming languages, frameworks, databases, cloud/tools (comma-separated)")
    tech_stack = st.text_area("Tech stack", placeholder="Python, Django, PostgreSQL, AWS S3")
    level = st.selectbox("Complexity level for questions", options=["beginner", "intermediate", "senior"], index=1)
    submitted = st.form_submit_button("Start screening / Generate questions")

def check_end_keywords(*texts):
    for t in texts:
        if t and any(kw in t.lower() for kw in END_KEYWORDS):
            return True
    return False

# --- Handle form submission ---
if submitted:
    if not full_name or not email or not phone or not tech_stack:
        st.error("Please provide at least: Full name, Email, Phone, and Tech stack.")
    elif not valid_email(email):
        st.error("Please provide a valid email address.")
    elif not valid_phone(phone):
        st.error("Please provide a valid phone number.")
    elif check_end_keywords(full_name, email, phone, desired_positions, tech_stack):
        st.info("Conversation end keyword detected. Thank you!")
        st.write("Thanks for your time. We'll be in touch about next steps.")
        st.stop()
    else:
        st.session_state["tech_stack"] = tech_stack
        st.session_state["level"] = level
        st.info("Generating tailored questions via OpenAI...")
        
        # Generate initial batch of questions (optional) to display
        result = generate_questions_via_llm(tech_stack, years, desired_positions, level=level)
        st.session_state["last_generation"] = result
        
        record = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "name": full_name,
            "email_anonymized": anonymize_email(email),
            "phone_masked": re.sub(r"\d(?=\d{4})", "*", re.sub(r"\D", "", phone)),
            "years_experience": years,
            "desired_positions": desired_positions,
            "location": location,
            "tech_stack": tech_stack,
            "questions_generated": result,
        }
        save_candidate_record(record)
        st.session_state["candidate_saved"] = True
        st.success("Candidate information recorded (simulated). Questions generated below.")



# --- Chat Interface for dynamic interview ---
st.markdown("### 💬 TalentScout Interview Chat")

# Start interview button
if not st.session_state.interview_started and st.session_state.get("tech_stack"):
    if st.button("🚀 Start Interview"):
        st.session_state.interview_started = True
        st.session_state.current_question = None  # triggers first dynamic question

# Display previous Q&A
for qa in st.session_state.qa_history:
    st.chat_message("assistant").markdown(f"**{qa['question']}**")
    st.chat_message("user").markdown(qa["answer"])

# --- Dynamic question loop ---
if st.session_state.interview_started:
    # Generate next question if current_question is None
    if st.session_state.current_question is None:
        tech_stack = st.session_state.get("tech_stack", "")
        level = st.session_state.get("level", "intermediate")
        qa_history = st.session_state.get("qa_history", [])
        prev_answers_text = "\n".join([f"Q: {qa['question']}\nA: {qa['answer']}" for qa in qa_history]) or "None"
        
        prompt = f"""
You are an interview assistant. The candidate's tech stack: {tech_stack}. Complexity level: {level}.
Previous Q&A (if any): 
{prev_answers_text}

Generate **one next technical screening question** tailored to the candidate.
If no more questions remain, respond with "INTERVIEW COMPLETE".
Return only the question text.
"""
# Use OpenAI first, fallback automatically if it fails
        try:
            next_question_raw = call_openai_generate(prompt)
            m = re.search(r"INTERVIEW COMPLETE|.+", next_question_raw, re.DOTALL)
            next_question = m.group(0).strip() if m else None
        except Exception as e:
            st.warning(f"OpenAI failed: {e}. Using local fallback.")
    # Use fallback generator for **one next question**
            tech_stack = st.session_state.get("tech_stack", "")
            level = st.session_state.get("level", "intermediate")
            fallback_qs = fallback_generate_questions([t.strip() for t in tech_stack.split(",")], level=level)
    # Pick next question that hasn’t been asked yet
            asked = [qa['question'] for qa in st.session_state.get("qa_history", [])]
            next_question = None
            for block in fallback_qs["questions"]:
                for q in block["questions"]:
                    if q not in asked:
                        next_question = q
                        break
                if next_question:
                    break
            if not next_question:
                next_question = "INTERVIEW COMPLETE"


        if not next_question or next_question.strip().upper() == "INTERVIEW COMPLETE":
            st.chat_message("assistant").markdown("✅ Interview complete! Thank you for your responses.")
            st.session_state.interview_started = False
        else:
            st.session_state.current_question = next_question

    # Show current question and accept answer
    if st.session_state.current_question:
        st.chat_message("assistant").markdown(st.session_state.current_question)
        user_answer = st.chat_input("Your answer:")
        if user_answer:
            st.session_state.qa_history.append({
                "question": st.session_state.current_question,
                "answer": user_answer
            })
            st.session_state.current_question = None  # triggers next question

# --- Sidebar ---
st.sidebar.header("Assistant Controls")
st.sidebar.write("End the conversation by typing `exit`, `quit`, `bye`, or `end` in any input.")
st.sidebar.write("If you want to use OpenAI for higher-quality questions, set the environment variable `OPENAI_API_KEY`.")
st.sidebar.write("Data is saved locally in `./data/candidates.json` as simulated/anonymized records.")

st.markdown("---")
st.caption("Prototype — TalentScout Hiring Assistant (for assignment). Data stored locally as simulated/anonymized records.")

