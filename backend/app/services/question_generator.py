from groq import Groq
from app.core.config import GROQ_API_KEY

client = Groq(api_key=GROQ_API_KEY)

def generate_question(field, language):
    """
    Generate a natural interview question for the given field.
    Uses Groq LLM instead of hardcoded questions.
    """

    if language == "hi":
        lang_instruction = "Ask the question in Hindi."
    else:
        lang_instruction = "Ask the question in English."

    prompt = f"""
You are an insurance claim investigation assistant.

Generate a clear conversational interview question to collect the following information:

Field: {field}

{lang_instruction}

Rules:
- Ask only ONE question
- Keep it simple and conversational
- Do not explain anything
- Return only the question
"""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "user", "content": prompt}
        ],
        temperature=0.3
    )

    return response.choices[0].message.content.strip()