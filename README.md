# TalentScout
Hiring Assistant collects candidate info and generates tailored technical questions based on their tech stack and experience. Uses OpenAI GPT or local fallback if unavailable. Features chat-style interview and stores anonymized data locally. Ideal for streamlined candidate screening.
# 🤖 TalentScout — Hiring Assistant

TalentScout is an AI-powered hiring assistant designed to streamline the candidate screening process. It collects candidate information, including name, email, phone, tech stack, and experience level, and generates tailored technical screening questions for each technology.  

Key features:  
- **Automated Question Generation**: Uses OpenAI GPT (GPT-3.5/GPT-4) to generate 3-5 targeted questions per technology.  
- **Fallback Mechanism**: If OpenAI API fails or quota is exceeded, a deterministic local generator produces relevant questions.  
- **Chat-Style Interview**: Supports interactive Q&A with dynamic follow-up questions.  
- **Anonymized Data Storage**: Saves candidate data locally in JSON format with email and phone anonymization.  
- **Customizable Complexity**: Questions can be beginner, intermediate, or senior level.  

This tool is ideal for recruiters, hiring teams, or educators seeking a fast, automated way to pre-screen candidates.
