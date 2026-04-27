import os
import re
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "llama-3.3-70b-versatile"


# ---------------- TEXT EXTRACTION ---------------- #
def extract_text(filepath):
    text = ""

    if filepath.endswith(".txt"):
        with open(filepath, "r", encoding="utf-8") as f:
            text = f.read()

    elif filepath.endswith(".pdf"):
        try:
            import PyPDF2
            with open(filepath, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    text += page.extract_text() or ""
        except:
            text = "Error reading PDF"

    return text.lower()


# ---------------- LAB RANGES ---------------- #
LAB_RANGES = {
    "glucose": (70, 140),
    "hemoglobin": (12, 17),
    "cholesterol": (125, 200),
    "platelets": (150000, 450000),
    "wbc": (4000, 11000),
    "rbc": (4, 6)
}


# ---------------- EXTRACT LAB VALUES ---------------- #
def extract_lab_values(text):
    values = {}

    for test in LAB_RANGES.keys():
        pattern = rf"{test}\s*[:\-]?\s*(\d+\.?\d*)"
        match = re.search(pattern, text)

        if match:
            values[test] = float(match.group(1))

    return values


# ---------------- INTERPRET LAB VALUES ---------------- #
def interpret_lab_values(values):
    interpretation = []

    for test, value in values.items():
        low, high = LAB_RANGES[test]

        if value < low:
            interpretation.append(f"{test.capitalize()} is LOW ({value})")
        elif value > high:
            interpretation.append(f"{test.capitalize()} is HIGH ({value})")
        else:
            interpretation.append(f"{test.capitalize()} is NORMAL ({value})")

    if not interpretation:
        interpretation.append("No lab values detected")

    return interpretation


# ---------------- EMERGENCY DETECTION ---------------- #
def detect_emergency(values):
    alerts = []

    if values.get("glucose", 0) > 300:
        alerts.append("🚨 Critical: Extremely high glucose")

    if values.get("hemoglobin", 20) < 7:
        alerts.append("🚨 Critical: Very low hemoglobin")

    if values.get("platelets", 999999) < 50000:
        alerts.append("🚨 Critical: Platelets dangerously low")

    return alerts if alerts else ["No critical alerts"]


# ---------------- AI ANALYSIS ---------------- #
def groq_analysis(text):
    try:
        prompt = f"""
        You are an expert medical AI.

        Provide structured output:

        🔍 Summary:
        📊 Risk Level:
        ⚠️ Key Issues:
        💊 Recommendations:
        🥗 Lifestyle Advice:

        Keep it simple and patient-friendly.

        Report:
        {text[:3000]}
        """

        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "You are a medical expert."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )

        return response.choices[0].message.content

    except Exception as e:
        return f"AI Error: {str(e)}"


# ---------------- MULTI AGENT ---------------- #
def multi_agent_analysis(text):
    roles = ["Cardiologist", "Dietician", "General Physician"]
    results = []

    for role in roles:
        try:
            res = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": f"You are a {role}. Give short advice."},
                    {"role": "user", "content": text[:2000]}
                ]
            )
            results.append(f"{role}:\n{res.choices[0].message.content}")

        except:
            results.append(f"{role}: Error")

    return "\n\n".join(results)


# ---------------- RISK SCORE ---------------- #
def calculate_risk(values, interpretation):
    score = 100

    for line in interpretation:
        if "HIGH" in line or "LOW" in line:
            score -= 15

    score = max(score, 30)

    if score >= 80:
        status = "Healthy"
    elif score >= 60:
        status = "Moderate Risk"
    else:
        status = "High Risk"

    return score, status


# ---------------- CHATBOT ---------------- #
def groq_chat(report_text, user_query):
    try:
        prompt = f"""
        Medical Report:
        {report_text[:2000]}

        Question:
        {user_query}

        Answer like a doctor in simple language.
        """

        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "You are a helpful medical assistant."},
                {"role": "user", "content": prompt}
            ]
        )

        return response.choices[0].message.content

    except Exception as e:
        return f"Chat Error: {str(e)}"


# ---------------- MAIN FUNCTION ---------------- #
def analyze_report(filepath):
    text = extract_text(filepath)

    # 🔬 Lab understanding
    lab_values = extract_lab_values(text)
    interpretation = interpret_lab_values(lab_values)
    emergency = detect_emergency(lab_values)

    # 🤖 AI + multi-agent
    ai_result = groq_analysis(text)
    doctors = multi_agent_analysis(text)

    # 📊 Risk
    score, status = calculate_risk(lab_values, interpretation)

    return {
        "raw_text": text[:1000],
        "ai_analysis": ai_result,
        "lab_values": lab_values,
        "lab_interpretation": interpretation,
        "emergency": emergency,
        "doctors": doctors,
        "risk_score": score,
        "status": status
    }
