# import os
# import json
# from dotenv import load_dotenv
# from flask import Flask, render_template, request, jsonify, session, redirect, url_for
# import firebase_admin
# from firebase_admin import credentials, auth, firestore
# from google import genai
# from pydantic import BaseModel, Field
# from typing import List

# # --- Speech-to-text model imports ---
# from transformers import WhisperProcessor, WhisperForConditionalGeneration
# import torch
# import io
# import numpy as np
# from pydub import AudioSegment
# import smtplib
# from email.mime.multipart import MIMEMultipart
# from email.mime.text import MIMEText
# from apscheduler.schedulers.background import BackgroundScheduler
# from datetime import datetime
# from json_repair import repair_json

# load_dotenv()

# app = Flask(__name__)
# app.secret_key = os.environ.get("FLASK_SECRET_KEY", "mca_placement_assistant_secret_secure_key")

# # ==========================================
# # 🧠 NLP CONFIGURATION (GEMINI API SETUP & SCHEMAS)
# # ==========================================
# ai_model = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

# # ==========================================
# # 📧 MAIL CONFIGURATION
# # ==========================================
# MAIL_SENDER = os.environ.get("MAIL_SENDER")
# MAIL_APP_PASSWORD = os.environ.get("MAIL_APP_PASSWORD")
# APP_BASE_URL = os.environ.get("APP_BASE_URL", "http://localhost:5000")  # change when deployed

# # ==========================================
# # 🎙️ SPEECH-TO-TEXT MODEL (fine-tuned Whisper)
# # ==========================================
# MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "stt_model")

# stt_processor = WhisperProcessor.from_pretrained(MODEL_DIR)
# stt_model = WhisperForConditionalGeneration.from_pretrained(MODEL_DIR)
# stt_model.eval()
# stt_device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
# stt_model.to(stt_device)

# # ==========================================
# # 🔁 MODEL FALLBACK HELPER
# # ==========================================
# MODEL_FALLBACKS = ["gemini-3.8-flash", "gemini-3.1-flash-lite", "gemini-3-flash"]
# def generate_with_fallback(contents):
#     last_error = None
#     for model_name in MODEL_FALLBACKS:
#         try:
#             return ai_model.models.generate_content(
#                 model=model_name,
#                 contents=contents
#             )
#         except Exception as e:
#             print(f"⚠️ Model '{model_name}' failed: {str(e)[:150]}")
#             last_error = e
#             continue
#     raise last_error


# # ==========================================
# # 📧 DAILY MCQ: GEMINI-BASED QUESTION GENERATOR
# # ==========================================
# def generate_mcq_batch(role, count=3):
#     """Generates `count` multiple-choice questions for the given target role using Gemini."""
#     mcq_prompt = f"""
#     You are creating a short daily practice quiz for an MCA student preparing for a {role} placement interview.

#     Generate exactly {count} multiple-choice questions covering core technical concepts relevant to {role}.
#     Each question must have exactly 4 options, with only one correct answer.

#     Return your response STRICTLY as raw JSON in this exact structure, with no markdown formatting or extra text:
#     [
#         {{
#             "question": "The question text",
#             "options": {{
#                 "A": "Option A text",
#                 "B": "Option B text",
#                 "C": "Option C text",
#                 "D": "Option D text"
#             }},
#             "correct_answer": "A"
#         }}
#     ]
#     """

#     ai_response = generate_with_fallback(mcq_prompt)
#     clean_json_str = ai_response.text.replace("```json", "").replace("```", "").strip()
#     try:
#         questions = json.loads(clean_json_str)
#     except json.JSONDecodeError:
#         questions = repair_json(clean_json_str, return_objects=True)
#     return questions


# def send_daily_mcq_email(recipient_email, user_document_slug, role, questions):
#     """Builds and sends one daily MCQ email linking to a single interactive quiz page."""

#     quiz_link = f"{APP_BASE_URL}/quiz/{user_document_slug}"

#     html_body = f"""
#     <html>
#     <body style="font-family: Arial, sans-serif; color:#1b1e1c;">
#         <h2>Your Daily Practice Questions</h2>
#         <p>Topic focus: <strong>{role}</strong></p>
#         <p>You have {len(questions)} new questions ready for today.</p>
#         <p style="margin-top:24px;">
#             <a href="{quiz_link}" style="background:#1a73e8; color:#fff; padding:12px 24px; border-radius:8px; text-decoration:none; font-weight:bold;">
#                 Take Today's Quiz
#             </a>
#         </p>
#         <p style="font-size:12px; color:#888;">This link opens all your questions on one page — works on any device.</p>
#     </body>
#     </html>
#     """

#     msg = MIMEMultipart("alternative")
#     msg["Subject"] = "Your CrackIt Daily Practice Questions"
#     msg["From"] = MAIL_SENDER
#     msg["To"] = recipient_email
#     msg.attach(MIMEText(html_body, "html"))

#     with smtplib.SMTP("smtp.gmail.com", 587) as server:
#         server.starttls()
#         server.login(MAIL_SENDER, MAIL_APP_PASSWORD)
#         server.sendmail(MAIL_SENDER, recipient_email, msg.as_string())


# def send_mcq_confirmation_email(recipient_email, role, slot_time):
#     """Sends a one-time confirmation when the user enables daily MCQs."""
#     html_body = f"""
#     <html>
#     <body style="font-family: Arial, sans-serif; color:#1b1e1c;">
#         <h2>Daily Practice Questions Enabled ✅</h2>
#         <p>You're all set! Starting today, you'll receive <strong>{MCQ_QUESTIONS_PER_EMAIL} practice questions</strong>
#         on <strong>{role}</strong> every day at <strong>{slot_time}</strong>, until you turn this off from your dashboard.</p>
#         <p style="font-size:12px; color:#888;">You can turn this off anytime from your CrackIt dashboard.</p>
#     </body>
#     </html>
#     """

#     msg = MIMEMultipart("alternative")
#     msg["Subject"] = "Daily Practice Questions Enabled — CrackIt"
#     msg["From"] = MAIL_SENDER
#     msg["To"] = recipient_email
#     msg.attach(MIMEText(html_body, "html"))

#     with smtplib.SMTP("smtp.gmail.com", 587) as server:
#         server.starttls()
#         server.login(MAIL_SENDER, MAIL_APP_PASSWORD)
#         server.sendmail(MAIL_SENDER, recipient_email, msg.as_string())


# def run_daily_mcq_job_for_time(slot_time):
#     """Sends MCQs only to users whose selected time slot matches the given time."""
#     users_ref = db.collection("users") \
#         .where("daily_mcq_enabled", "==", True) \
#         .where("daily_mcq_time", "==", slot_time) \
#         .stream()

#     for user_doc in users_ref:
#         user_data = user_doc.to_dict()
#         email = user_data.get("email")
#         role = user_data.get("targetRole") or "Software Developer"

#         if not email:
#             continue

#         try:
#             questions = generate_mcq_batch(role, count=MCQ_QUESTIONS_PER_EMAIL)
#             db.collection("users").document(user_doc.id).update({"last_mcq_batch": questions})
#             send_daily_mcq_email(email, user_doc.id, role, questions)
#             print(f"✅ Sent daily MCQ to {email}")
#         except Exception as e:
#             print(f"⚠️ Failed to send MCQ to {email}: {str(e)}")


# def run_daily_mcq_job():
#     """Manual/test trigger -- sends to ALL opted-in users regardless of time slot."""
#     users_ref = db.collection("users").where("daily_mcq_enabled", "==", True).stream()

#     for user_doc in users_ref:
#         user_data = user_doc.to_dict()
#         email = user_data.get("email")
#         role = user_data.get("targetRole") or "Software Developer"

#         if not email:
#             continue

#         try:
#             questions = generate_mcq_batch(role, count=MCQ_QUESTIONS_PER_EMAIL)
#             db.collection("users").document(user_doc.id).update({"last_mcq_batch": questions})
#             send_daily_mcq_email(email, user_doc.id, role, questions)
#             print(f"✅ Sent daily MCQ to {email}")
#         except Exception as e:
#             print(f"⚠️ Failed to send MCQ to {email}: {str(e)}")


# def scheduled_mcq_check():
#     """Runs every minute; only actually sends if current time matches a defined slot."""
#     current_time = datetime.now().strftime("%H:%M")
#     print(f"⏰ Scheduler check at {current_time}")
#     if current_time in MCQ_TIME_SLOTS:
#         run_daily_mcq_job_for_time(current_time)


# class TopicEvaluation(BaseModel):
#     topic: str = Field(description="Name of the technical topic discussed")
#     score: int = Field(description="Performance score out of 100")
#     status: str = Field(description="Strong, Needs Improvement, or Weak")
#     improvement_tip: str = Field(description="1-sentence actionable study tip")

# class EvaluationReport(BaseModel):
#     communication_score: int
#     communication_feedback: str
#     overall_summary: str
#     topic_evaluation: List[TopicEvaluation]
#     roadmap: List[str]

# # ==========================================
# # 🔥 FIREBASE CONFIGURATION
# # ==========================================
# try:
#     cred = credentials.Certificate("serviceAccountKey.json")
#     firebase_admin.initialize_app(cred)
#     db = firestore.client()
# except Exception as e:
#     print(f"Firebase Initialization Error: {e}")


# def get_doc_slug(email: str) -> str:
#     return email.replace('.', '_').replace('@', '_')


# @app.route('/')
# def index():
#     if 'user_id' in session:
#         return redirect(url_for('welcome'))
#     return render_template('auth.html')

# @app.route('/register', methods=['POST'])
# def register():
#     try:
#         data = request.get_json()
#         email = data.get('email', '').strip().lower()

#         if not email:
#             return jsonify({"status": "error", "message": "Email is required."}), 400

#         user_document_slug = get_doc_slug(email)

#         user_profile_stub = {
#             "name": "",
#             "email": email,
#             "targetRole": "",
#             "skillLevel": "",
#             "primaryLanguage": "",
#             "coreFramework": "",
#             "created_at": firestore.SERVER_TIMESTAMP,
#             "interview_sessions": [],
#             "interview_history": [],
#             "question_count": 0,
#             "topic_breakdown": [],
#             "learning_roadmap": [],
#             "daily_mcq_enabled": False,
#             "daily_mcq_time": None
#         }

#         db.collection("users").document(user_document_slug).set(user_profile_stub)
#         return jsonify({"status": "success", "message": "Database profile configured!"}), 201
#     except Exception as e:
#         return jsonify({"status": "error", "message": str(e)}), 500

# @app.route('/login', methods=['POST'])
# def login():
#     try:
#         data = request.get_json()
#         id_token = data.get('idToken')

#         if not id_token:
#             return jsonify({"status": "error", "message": "Token missing."}), 400

#         decoded_token = auth.verify_id_token(id_token, clock_skew_seconds=60)
#         uid = decoded_token['uid']
#         email = decoded_token.get('email', '').strip().lower()

#         session['user_id'] = uid
#         session['email'] = email

#         return jsonify({"status": "success", "message": "Verified!"}), 200
#     except Exception as e:
#         print(f"CRITICAL LOGIN ERROR DETECTED: {str(e)}")
#         return jsonify({"status": "error", "message": f"Backend Error: {str(e)}"}), 401

# @app.route('/welcome')
# def welcome():
#     if 'user_id' not in session:
#         return redirect(url_for('index'))
#     return render_template('welcome.html', email=session['email'])

# @app.route('/onboarding')
# def onboarding():
#     if 'user_id' not in session:
#         return redirect(url_for('index'))
#     return render_template('onboarding.html')

# @app.route('/submit-onboarding', methods=['POST'])
# def submit_onboarding():
#     if 'user_id' not in session:
#         return redirect(url_for('index'))

#     try:
#         full_name = request.form.get('full_name')
#         chosen_role = request.form.get('job_role')
#         exp_level = request.form.get('experience')
#         primary_lang = request.form.get('primary_language')
#         core_framework = request.form.get('core_framework')

#         session['full_name'] = full_name
#         session['job_role'] = chosen_role
#         session['experience_level'] = exp_level
#         session['primary_language'] = primary_lang
#         session['core_framework'] = core_framework

#         user_email = session.get('email')
#         user_document_slug = get_doc_slug(user_email)

#         db.collection("users").document(user_document_slug).update({
#             "name": full_name,
#             "targetRole": chosen_role,
#             "skillLevel": exp_level,
#             "primaryLanguage": primary_lang,
#             "coreFramework": core_framework
#         })

#         print(f"✅ STRUCTURAL CONTEXT PROFILE ACQUIRED FOR: {full_name}")
#         return redirect(url_for('practice_dashboard'))

#     except Exception as e:
#         print(f"Profile update tracking error exception context: {str(e)}")
#         return f"Operational application update error failed: {str(e)}", 500

# @app.route('/practice-dashboard')
# def practice_dashboard():
#     if 'user_id' not in session:
#         return redirect(url_for('index'))
#     return render_template('dashboard.html')

# # ==========================================
# # 🤖 ACTIVE NLP AI CHAT ENGINE ENDPOINTS
# # ==========================================

# @app.route('/generate-ai-question', methods=['POST'])
# def generate_ai_question():
#     """Triggered on chat load. Resets Firestore history/count and asks Question 1."""
#     try:
#         role = session.get('job_role', 'Software Developer')
#         tier = session.get('experience_level', 'Intermediate')
#         lang = session.get('primary_language', 'Python')
#         framework = session.get('core_framework', 'React / Node.js')

#         system_prompt = f"""
#         You are a highly professional Technical Corporate Recruiter interviewing an MCA graduate candidate.
#         Candidate Target Profile Metrics:
#         - Job Track: {role}
#         - Experience Tier: {tier}
#         - Language Baseline: {lang}
#         - Framework Eco-system: {framework}

#         Task: Generate the very FIRST technical question for this interview session.
#         Focus strictly on core technical logic, structural concepts, or database query structures relevant to their stack.
#         Keep your message brief and conversational (under 3 sentences). Do not provide options or answers.
#         """

#         ai_response = generate_with_fallback(system_prompt)

#         first_question = ai_response.text

#         user_email = session.get('email')
#         user_document_slug = get_doc_slug(user_email)

#         db.collection("users").document(user_document_slug).update({
#             "interview_history": [{"role": "interviewer", "text": first_question}],
#             "question_count": 1
#         })

#         return jsonify({"status": "ongoing", "next_question": first_question, "count": 1})

#     except Exception as e:
#         return jsonify({"status": "error", "next_question": f"AI Engine Connection Error: {str(e)}"}), 500


# @app.route('/process-chat-reply', methods=['POST'])
# def process_chat_reply():
#     try:
#         data = request.get_json()
#         user_reply = data.get('message', '').strip()

#         user_email = session.get('email')
#         user_document_slug = get_doc_slug(user_email)

#         user_doc = db.collection("users").document(user_document_slug).get()
#         user_data = user_doc.to_dict()
#         history = user_data.get("interview_history", [])
#         count = user_data.get("question_count", 1)

#         role = session.get('job_role', 'Software Developer')
#         tier = session.get('experience_level', 'Intermediate')
#         lang = session.get('primary_language', 'Python')
#         framework = session.get('core_framework', 'React / Node.js')

#         history.append({"role": "candidate", "text": user_reply})

#         if count >= 10:
#             evaluation_prompt = f"""
#             You are an expert technical recruiter and engineering manager conducting a placement evaluation for an MCA graduate candidate tracking towards a {tier} {role} position.

#             Here is the absolute complete text transcript log of the 10-question interaction:
#             {history}

#             Task: Perform a deep structural and linguistic text analysis on the candidate's answers.

#             1. Identify the key technical topic or area of each question asked, evaluate how well they answered it out of 100, and provide a 1-sentence tip.
#             2. Evaluate overall "Communication Skills" out of 100 with a descriptive feedback summary.
#             3. Compile a master answer key containing EVERY single question asked during this session along with its ideal technical benchmark response answer.
#             4. Provide an actionable step-by-step development roadmap.

#             Return your response STRICTLY as a raw JSON payload matching this explicit structure without any markdown code block formatting or wrapper tags:
#             {{
#                 "communication_score": 85,
#                 "communication_feedback": "Your articulation was clear, but you should avoid using casual filler words during technical definitions.",
#                 "overall_summary": "A comprehensive summary of their technical readiness for a corporate placement environment.",
#                 "topic_evaluation": [
#                     {{
#                         "topic": "Topic Name (e.g., OOPS Concepts)",
#                         "score": 80,
#                         "status": "Strong / Needs Improvement / Weak",
#                         "improvement_tip": "Focus on understanding the practical difference between abstract classes and interfaces."
#                     }}
#                 ],
#                 "answer_key": [
#                     {{
#                         "question": "The question string asked by interviewer...",
#                         "ideal_answer": "The comprehensive benchmark technical solution or concept standard answer definition goes here."
#                     }}
#                 ],
#                 "roadmap": [
#                     "Review structural OOPS architecture templates weekly.",
#                     "Practice hands-on coding scenarios for database indexing configurations daily."
#                 ]
#             }}
#             """

#             ai_response = generate_with_fallback(evaluation_prompt)

#             clean_json_str = ai_response.text.replace("```json", "").replace("```", "").strip()
#             try:
#                 report_data = json.loads(clean_json_str)
#             except json.JSONDecodeError:
#                 report_data = repair_json(clean_json_str, return_objects=True)

#             db.collection("users").document(user_document_slug).update({
#                 "topic_breakdown": report_data.get("topic_evaluation", []),
#                 "learning_roadmap": report_data.get("roadmap", []),
#                 "communication": {
#                     "score": report_data.get("communication_score", 0),
#                     "feedback": report_data.get("communication_feedback", "")
#                 },
#                 "interview_history": [],
#                 "question_count": 0
#             })

#             db.collection("users").document(user_document_slug).update({
#                 "session_history": firestore.ArrayUnion([{
#                     "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
#                     "communication_score": report_data.get("communication_score", 0),
#                     "topic_breakdown": report_data.get("topic_evaluation", [])
#                 }])
#             })

#             report_data["daily_mcq_enabled"] = db.collection("users").document(user_document_slug).get().to_dict().get("daily_mcq_enabled", False)

#             return jsonify({"status": "completed", "report": report_data})

#         count += 1

#         next_question_prompt = f"""
#         Review the interview interaction transcript history accumulated so far: {history}

#         You are a corporate recruiter conducting a 10-question placement mock interview for an MCA student targeted for a {tier} {role} stack.
#         This request is for Question Number {count} of 10.

#         CRITICAL DIRECTION: The candidate's last answer might be brief, incomplete, or they may say they don't know/want to skip.
#         Acknowledge this gracefully in exactly 1 brief sentence (e.g., "No problem, let's pivot.").
#         Then, you MUST explicitly present the NEXT progressive technical logic, systems design, or query processing question.

#         Keep your total response under 4 sentences. Do not supply the solution or code. End your response with a clear question.
#         """

#         ai_response = generate_with_fallback(next_question_prompt)

#         next_question = ai_response.text
#         history.append({"role": "interviewer", "text": next_question})

#         db.collection("users").document(user_document_slug).update({
#             "interview_history": history,
#             "question_count": count
#         })

#         return jsonify({"status": "ongoing", "next_question": next_question, "count": count})

#     except Exception as e:
#         print(f"CRITICAL EXECUTION FALLBACK EXCEPTION: {str(e)}")
#         return jsonify({"status": "error", "next_question": f"AI processing pipeline error: {str(e)}"}), 500


# # ==========================================
# # 🎙️ SPEECH-TO-TEXT ENDPOINT
# # ==========================================
# @app.route('/transcribe', methods=['POST'])
# def transcribe_audio():
#     audio_file = request.files.get('audio')
#     if not audio_file:
#         return jsonify({"error": "No audio file provided"}), 400

#     try:
#         audio_bytes = audio_file.read()
#         audio_segment = AudioSegment.from_file(io.BytesIO(audio_bytes))
#         audio_segment = audio_segment.set_frame_rate(16000).set_channels(1)

#         samples = np.array(audio_segment.get_array_of_samples()).astype(np.float32)
#         samples /= np.iinfo(audio_segment.array_type).max  # normalize to [-1, 1]

#         input_features = stt_processor.feature_extractor(samples, sampling_rate=16000).input_features
#         input_tensor = torch.tensor(input_features).to(stt_device)

#         with torch.no_grad():
#             predicted_ids = stt_model.generate(input_tensor)
#         transcript = stt_processor.batch_decode(predicted_ids, skip_special_tokens=True)[0]

#         return jsonify({"transcript": transcript})
#     except Exception as e:
#         print(f"TRANSCRIPTION ERROR: {str(e)}")
#         return jsonify({"error": f"Transcription failed: {str(e)}"}), 500


# @app.route('/finish-interview-early', methods=['POST'])
# def finish_interview_early():
#     """Lets the user end the interview early and get feedback on whatever was answered so far."""
#     try:
#         user_email = session.get('email')
#         user_document_slug = get_doc_slug(user_email)

#         user_doc = db.collection("users").document(user_document_slug).get()
#         user_data = user_doc.to_dict()
#         history = user_data.get("interview_history", [])

#         role = session.get('job_role', 'Software Developer')
#         tier = session.get('experience_level', 'Intermediate')

#         answered_count = len([h for h in history if h.get("role") == "candidate"])
#         if answered_count == 0:
#             return jsonify({"status": "error", "message": "Please answer at least one question before finishing."}), 400

#         evaluation_prompt = f"""
#         You are an expert technical recruiter and engineering manager conducting a placement evaluation for an MCA graduate candidate tracking towards a {tier} {role} position.

#         The candidate chose to end the interview early after answering {answered_count} question(s).
#         Here is the transcript log of the questions and answers completed so far:
#         {history}

#         Task: Perform a deep structural and linguistic text analysis on the candidate's answers so far.

#         1. Identify the key technical topic or area of each question asked, evaluate how well they answered it out of 100, and provide a 1-sentence tip.
#         2. Evaluate overall "Communication Skills" out of 100 with a descriptive feedback summary, based only on the answers given.
#         3. Compile a master answer key containing EVERY question asked so far along with its ideal technical benchmark response answer.
#         4. Provide an actionable step-by-step development roadmap, taking into account that this was a partial session.

#         Return your response STRICTLY as a raw JSON payload matching this explicit structure without any markdown code block formatting or wrapper tags:
#         {{
#             "communication_score": 85,
#             "communication_feedback": "Your articulation was clear, but you should avoid using casual filler words during technical definitions.",
#             "overall_summary": "A comprehensive summary of their technical readiness based on the partial session.",
#             "topic_evaluation": [
#                 {{
#                     "topic": "Topic Name (e.g., OOPS Concepts)",
#                     "score": 80,
#                     "status": "Strong / Needs Improvement / Weak",
#                     "improvement_tip": "Focus on understanding the practical difference between abstract classes and interfaces."
#                 }}
#             ],
#             "answer_key": [
#                 {{
#                     "question": "The question string asked by interviewer...",
#                     "ideal_answer": "The comprehensive benchmark technical solution or concept standard answer definition goes here."
#                 }}
#             ],
#             "roadmap": [
#                 "Review structural OOPS architecture templates weekly.",
#                 "Practice hands-on coding scenarios for database indexing configurations daily."
#             ]
#         }}
#         """

#         ai_response = generate_with_fallback(evaluation_prompt)

#         clean_json_str = ai_response.text.replace("```json", "").replace("```", "").strip()
#         try:
#             report_data = json.loads(clean_json_str)
#         except json.JSONDecodeError:
#             report_data = repair_json(clean_json_str, return_objects=True)

#         db.collection("users").document(user_document_slug).update({
#             "topic_breakdown": report_data.get("topic_evaluation", []),
#             "learning_roadmap": report_data.get("roadmap", []),
#             "communication": {
#                 "score": report_data.get("communication_score", 0),
#                 "feedback": report_data.get("communication_feedback", "")
#             },
#             "interview_history": [],
#             "question_count": 0
#         })

#         db.collection("users").document(user_document_slug).update({
#             "session_history": firestore.ArrayUnion([{
#                 "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
#                 "communication_score": report_data.get("communication_score", 0),
#                 "topic_breakdown": report_data.get("topic_evaluation", [])
#             }])
#         })

#         report_data["daily_mcq_enabled"] = db.collection("users").document(user_document_slug).get().to_dict().get("daily_mcq_enabled", False)

#         return jsonify({"status": "completed", "report": report_data})

#     except Exception as e:
#         print(f"CRITICAL EARLY-FINISH EXCEPTION: {str(e)}")
#         return jsonify({"status": "error", "message": f"AI processing error: {str(e)}"}), 500


# # ==========================================
# # 🧪 TEMPORARY TEST ROUTE — remove once MCQ generation is confirmed working
# # ==========================================
# @app.route('/test-mcq-gen')
# def test_mcq_gen():
#     questions = generate_mcq_batch("Software Developer", count=MCQ_QUESTIONS_PER_EMAIL)
#     return jsonify(questions)


# @app.route('/test-send-daily-mcq')
# def test_send_daily_mcq():
#     run_daily_mcq_job()
#     return jsonify({"status": "done"})


# # ==========================================
# # 📧 DAILY MCQ: TOGGLE ON/OFF + TIME PREFERENCE
# # ==========================================
# MCQ_TIME_SLOTS = ["08:00", "13:00", "13:10", "18:00", "20:45"]  # 24-hr format: 8 AM, 12 PM, 6 PM, 9 PM
# MCQ_QUESTIONS_PER_EMAIL = 7

# @app.route('/toggle-daily-mcq', methods=['POST'])
# def toggle_daily_mcq():
#     try:
#         user_email = session.get('email')
#         if not user_email:
#             return jsonify({"status": "error", "message": "Not logged in."}), 401

#         data = request.get_json() or {}
#         user_document_slug = get_doc_slug(user_email)
#         user_doc = db.collection("users").document(user_document_slug).get()
#         user_data = user_doc.to_dict() or {}

#         current_state = user_data.get("daily_mcq_enabled", False)
#         new_state = not current_state

#         update_payload = {"daily_mcq_enabled": new_state}

#         # If turning ON, require and store a valid time slot
#         if new_state:
#             selected_time = data.get("time")
#             if selected_time not in MCQ_TIME_SLOTS:
#                 return jsonify({"status": "error", "message": "Please select a valid time slot."}), 400
#             update_payload["daily_mcq_time"] = selected_time

#         db.collection("users").document(user_document_slug).update(update_payload)

#         # Send a confirmation email right when the user turns it on
#         if new_state:
#             try:
#                 role = user_data.get("targetRole") or "Software Developer"
#                 send_mcq_confirmation_email(user_email, role, update_payload["daily_mcq_time"])
#             except Exception as mail_err:
#                 print(f"⚠️ Failed to send confirmation email: {str(mail_err)}")

#         return jsonify({
#             "status": "success",
#             "daily_mcq_enabled": new_state,
#             "daily_mcq_time": update_payload.get("daily_mcq_time", user_data.get("daily_mcq_time"))
#         })
#     except Exception as e:
#         print(f"TOGGLE MCQ ERROR: {str(e)}")
#         return jsonify({"status": "error", "message": str(e)}), 500


# @app.route('/mcq-time-slots')
# def mcq_time_slots():
#     """Lets the frontend fetch the available time options to build the dropdown."""
#     return jsonify({"slots": MCQ_TIME_SLOTS})


# # ==========================================
# # 📧 DAILY MCQ: INTERACTIVE QUIZ PAGE (single page, all questions, no per-click navigation)
# # ==========================================
# @app.route('/quiz/<uid>')
# def quiz_page(uid):
#     """Renders all of today's MCQ questions on a single page — works cross-device since it
#     only depends on the uid in the URL, not on session/cookies."""
#     user_doc = db.collection("users").document(uid).get()
#     user_data = user_doc.to_dict() or {}
#     last_batch = user_data.get("last_mcq_batch", [])
#     role = user_data.get("targetRole", "Software Developer")
#     return render_template('quiz.html', uid=uid, questions=last_batch, role=role)


# @app.route('/api/mcq-answer', methods=['POST'])
# def api_mcq_answer():
#     """Called via AJAX from the quiz page when an option is clicked. Returns JSON so the
#     page can color the button instantly instead of navigating to a new page."""
#     try:
#         data = request.get_json()
#         uid = data.get('uid')
#         qidx = int(data.get('qidx'))
#         choice = data.get('choice')

#         user_doc = db.collection("users").document(uid).get()
#         user_data = user_doc.to_dict() or {}
#         last_batch = user_data.get("last_mcq_batch", [])

#         if qidx >= len(last_batch):
#             return jsonify({"status": "error", "message": "Question not found."}), 400

#         question_data = last_batch[qidx]
#         correct = question_data.get("correct_answer")
#         is_correct = (choice == correct)

#         response_record = {
#             "question": question_data.get("question"),
#             "chosen": choice,
#             "correct_answer": correct,
#             "was_correct": is_correct,
#             "answered_at": firestore.SERVER_TIMESTAMP
#         }
#         db.collection("users").document(uid).collection("mcq_responses").add(response_record)

#         return jsonify({"status": "success", "was_correct": is_correct, "correct_answer": correct})
#     except Exception as e:
#         print(f"MCQ ANSWER API ERROR: {str(e)}")
#         return jsonify({"status": "error", "message": str(e)}), 500


# # ==========================================
# # 📊 COMBINED PROGRESS: INTERVIEW + MCQ
# # ==========================================
# @app.route('/progress')
# def get_progress():
#     if 'user_id' not in session:
#         return jsonify({"status": "error", "message": "Not logged in."}), 401
#     try:
#         user_email = session.get('email')
#         user_document_slug = get_doc_slug(user_email)
#         user_doc = db.collection("users").document(user_document_slug).get()
#         user_data = user_doc.to_dict() or {}

#         session_history = user_data.get("session_history", [])

#         mcq_docs = db.collection("users").document(user_document_slug).collection("mcq_responses").stream()
#         mcq_list = [d.to_dict() for d in mcq_docs]
#         total_mcq = len(mcq_list)
#         correct_mcq = len([m for m in mcq_list if m.get("was_correct")])
#         mcq_accuracy = round((correct_mcq / total_mcq) * 100, 1) if total_mcq > 0 else 0

#         avg_communication = 0
#         if session_history:
#             avg_communication = round(
#                 sum(s.get("communication_score", 0) for s in session_history) / len(session_history), 1
#             )

#         return jsonify({
#             "status": "success",
#             "interview_sessions_count": len(session_history),
#             "avg_communication_score": avg_communication,
#             "session_history": session_history,
#             "mcq_total": total_mcq,
#             "mcq_correct": correct_mcq,
#             "mcq_accuracy": mcq_accuracy
#         })
#     except Exception as e:
#         return jsonify({"status": "error", "message": str(e)}), 500


# # ==========================================
# # ⏰ START THE BACKGROUND SCHEDULER
# # ==========================================
# if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not app.debug:
#     scheduler = BackgroundScheduler()
#     scheduler.add_job(scheduled_mcq_check, 'cron', minute='*', misfire_grace_time=120, coalesce=True)  # checks every minute, tolerant of slight delays
#     scheduler.start()
#     print("⏰ Scheduler started")


# @app.route('/logout', methods=['POST'])
# def logout():
#     session.clear()
#     return jsonify({"status": "success", "message": "Logged out."}), 200

# if __name__ == '__main__':
#     app.run(debug=True, port=5000, use_reloader=False)


import os
import json
import requests
from collections import defaultdict
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import firebase_admin
from firebase_admin import credentials, auth, firestore
from google import genai
from pydantic import BaseModel, Field
from typing import List

# --- Speech-to-text model imports ---
from transformers import WhisperProcessor, WhisperForConditionalGeneration
import torch
import io
import numpy as np
from pydub import AudioSegment
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime
from json_repair import repair_json

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "mca_placement_assistant_secret_secure_key")

# ==========================================
# 🧠 NLP CONFIGURATION (GEMINI API SETUP & SCHEMAS)
# ==========================================
ai_model = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

# ==========================================
# 📧 MAIL CONFIGURATION
# ==========================================
MAIL_SENDER = os.environ.get("MAIL_SENDER")
MAIL_APP_PASSWORD = os.environ.get("MAIL_APP_PASSWORD")
APP_BASE_URL = os.environ.get("APP_BASE_URL", "http://localhost:5000")  # change when deployed

# ==========================================
# 🎥 YOUTUBE DATA API (weak-topic recommendations)
# ==========================================
YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY")


def get_youtube_recommendation(topic):
    """Fetches a single top YouTube video recommendation for the given topic.
    Returns None (and never raises) if the key is missing or the request fails,
    so this never breaks the report-generation flow."""
    if not YOUTUBE_API_KEY or not topic:
        return None
    try:
        params = {
            "part": "snippet",
            "q": f"{topic} tutorial",
            "type": "video",
            "maxResults": 1,
            "safeSearch": "strict",
            "key": YOUTUBE_API_KEY
        }
        resp = requests.get("https://www.googleapis.com/youtube/v3/search", params=params, timeout=8)
        data = resp.json()
        items = data.get("items", [])
        if not items:
            return None
        video = items[0]
        video_id = video.get("id", {}).get("videoId")
        if not video_id:
            return None
        snippet = video.get("snippet", {})
        return {
            "title": snippet.get("title", "Recommended video"),
            "video_id": video_id,
            "video_url": f"https://www.youtube.com/watch?v={video_id}",
            "thumbnail": snippet.get("thumbnails", {}).get("medium", {}).get("url", "")
        }
    except Exception as e:
        print(f"⚠️ YouTube recommendation fetch failed for '{topic}': {str(e)}")
        return None


def attach_youtube_recommendations(topic_evaluation):
    """Adds a `youtube_recommendation` field to each weak / needs-improvement topic
    in the topic_evaluation list. Leaves 'Strong' topics untouched."""
    for topic_item in topic_evaluation:
        status = (topic_item.get("status") or "").lower()
        if "weak" in status or "improvement" in status:
            rec = get_youtube_recommendation(topic_item.get("topic", ""))
            if rec:
                topic_item["youtube_recommendation"] = rec
    return topic_evaluation


# ==========================================
# 🎙️ SPEECH-TO-TEXT MODEL (fine-tuned Whisper)
# ==========================================
MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "stt_model")

stt_processor = WhisperProcessor.from_pretrained(MODEL_DIR)
stt_model = WhisperForConditionalGeneration.from_pretrained(MODEL_DIR)
stt_model.eval()
stt_device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
stt_model.to(stt_device)

# ==========================================
# 🔁 MODEL FALLBACK HELPER
# ==========================================
MODEL_FALLBACKS = ["gemini-3.8-flash", "gemini-3.1-flash-lite", "gemini-3-flash"]
def generate_with_fallback(contents):
    last_error = None
    for model_name in MODEL_FALLBACKS:
        try:
            return ai_model.models.generate_content(
                model=model_name,
                contents=contents
            )
        except Exception as e:
            print(f"⚠️ Model '{model_name}' failed: {str(e)[:150]}")
            last_error = e
            continue
    raise last_error


# ==========================================
# 📧 DAILY MCQ: GEMINI-BASED QUESTION GENERATOR
# ==========================================
def generate_mcq_batch(role, count=3):
    """Generates `count` multiple-choice questions for the given target role using Gemini."""
    mcq_prompt = f"""
    You are creating a short daily practice quiz for an MCA student preparing for a {role} placement interview.

    Generate exactly {count} multiple-choice questions covering core technical concepts relevant to {role}.
    Each question must have exactly 4 options, with only one correct answer.

    Return your response STRICTLY as raw JSON in this exact structure, with no markdown formatting or extra text:
    [
        {{
            "question": "The question text",
            "options": {{
                "A": "Option A text",
                "B": "Option B text",
                "C": "Option C text",
                "D": "Option D text"
            }},
            "correct_answer": "A"
        }}
    ]
    """

    ai_response = generate_with_fallback(mcq_prompt)
    clean_json_str = ai_response.text.replace("```json", "").replace("```", "").strip()
    try:
        questions = json.loads(clean_json_str)
    except json.JSONDecodeError:
        questions = repair_json(clean_json_str, return_objects=True)
    return questions


def send_daily_mcq_email(recipient_email, user_document_slug, role, questions):
    """Builds and sends one daily MCQ email linking to a single interactive quiz page."""

    quiz_link = f"{APP_BASE_URL}/quiz/{user_document_slug}"

    html_body = f"""
    <html>
    <body style="font-family: Arial, sans-serif; color:#1b1e1c;">
        <h2>Your Daily Practice Questions</h2>
        <p>Topic focus: <strong>{role}</strong></p>
        <p>You have {len(questions)} new questions ready for today.</p>
        <p style="margin-top:24px;">
            <a href="{quiz_link}" style="background:#1a73e8; color:#fff; padding:12px 24px; border-radius:8px; text-decoration:none; font-weight:bold;">
                Take Today's Quiz
            </a>
        </p>
        <p style="font-size:12px; color:#888;">This link opens all your questions on one page — works on any device.</p>
    </body>
    </html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = "Your CrackIt Daily Practice Questions"
    msg["From"] = MAIL_SENDER
    msg["To"] = recipient_email
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(MAIL_SENDER, MAIL_APP_PASSWORD)
        server.sendmail(MAIL_SENDER, recipient_email, msg.as_string())


def send_mcq_confirmation_email(recipient_email, role, slot_time):
    """Sends a one-time confirmation when the user enables daily MCQs."""
    html_body = f"""
    <html>
    <body style="font-family: Arial, sans-serif; color:#1b1e1c;">
        <h2>Daily Practice Questions Enabled ✅</h2>
        <p>You're all set! Starting today, you'll receive <strong>{MCQ_QUESTIONS_PER_EMAIL} practice questions</strong>
        on <strong>{role}</strong> every day at <strong>{slot_time}</strong>, until you turn this off from your dashboard.</p>
        <p style="font-size:12px; color:#888;">You can turn this off anytime from your CrackIt dashboard.</p>
    </body>
    </html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = "Daily Practice Questions Enabled — CrackIt"
    msg["From"] = MAIL_SENDER
    msg["To"] = recipient_email
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(MAIL_SENDER, MAIL_APP_PASSWORD)
        server.sendmail(MAIL_SENDER, recipient_email, msg.as_string())


def run_daily_mcq_job_for_time(slot_time):
    """Sends MCQs only to users whose selected time slot matches the given time."""
    users_ref = db.collection("users") \
        .where("daily_mcq_enabled", "==", True) \
        .where("daily_mcq_time", "==", slot_time) \
        .stream()

    for user_doc in users_ref:
        user_data = user_doc.to_dict()
        email = user_data.get("email")
        role = user_data.get("targetRole") or "Software Developer"

        if not email:
            continue

        try:
            questions = generate_mcq_batch(role, count=MCQ_QUESTIONS_PER_EMAIL)
            db.collection("users").document(user_doc.id).update({"last_mcq_batch": questions})
            send_daily_mcq_email(email, user_doc.id, role, questions)
            print(f"✅ Sent daily MCQ to {email}")
        except Exception as e:
            print(f"⚠️ Failed to send MCQ to {email}: {str(e)}")


def run_daily_mcq_job():
    """Manual/test trigger -- sends to ALL opted-in users regardless of time slot."""
    users_ref = db.collection("users").where("daily_mcq_enabled", "==", True).stream()

    for user_doc in users_ref:
        user_data = user_doc.to_dict()
        email = user_data.get("email")
        role = user_data.get("targetRole") or "Software Developer"

        if not email:
            continue

        try:
            questions = generate_mcq_batch(role, count=MCQ_QUESTIONS_PER_EMAIL)
            db.collection("users").document(user_doc.id).update({"last_mcq_batch": questions})
            send_daily_mcq_email(email, user_doc.id, role, questions)
            print(f"✅ Sent daily MCQ to {email}")
        except Exception as e:
            print(f"⚠️ Failed to send MCQ to {email}: {str(e)}")


def scheduled_mcq_check():
    """Runs every minute; only actually sends if current time matches a defined slot."""
    current_time = datetime.now().strftime("%H:%M")
    print(f"⏰ Scheduler check at {current_time}")
    if current_time in MCQ_TIME_SLOTS:
        run_daily_mcq_job_for_time(current_time)


class TopicEvaluation(BaseModel):
    topic: str = Field(description="Name of the technical topic discussed")
    score: int = Field(description="Performance score out of 100")
    status: str = Field(description="Strong, Needs Improvement, or Weak")
    improvement_tip: str = Field(description="1-sentence actionable study tip")

class EvaluationReport(BaseModel):
    communication_score: int
    communication_feedback: str
    overall_summary: str
    topic_evaluation: List[TopicEvaluation]
    roadmap: List[str]

# ==========================================
# 🔥 FIREBASE CONFIGURATION
# ==========================================
try:
    cred = credentials.Certificate("serviceAccountKey.json")
    firebase_admin.initialize_app(cred)
    db = firestore.client()
except Exception as e:
    print(f"Firebase Initialization Error: {e}")


def get_doc_slug(email: str) -> str:
    return email.replace('.', '_').replace('@', '_')


@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('welcome'))
    return render_template('auth.html')

@app.route('/register', methods=['POST'])
def register():
    try:
        data = request.get_json()
        email = data.get('email', '').strip().lower()

        if not email:
            return jsonify({"status": "error", "message": "Email is required."}), 400

        user_document_slug = get_doc_slug(email)

        user_profile_stub = {
            "name": "",
            "email": email,
            "targetRole": "",
            "skillLevel": "",
            "primaryLanguage": "",
            "coreFramework": "",
            "created_at": firestore.SERVER_TIMESTAMP,
            "interview_sessions": [],
            "interview_history": [],
            "question_count": 0,
            "topic_breakdown": [],
            "learning_roadmap": [],
            "daily_mcq_enabled": False,
            "daily_mcq_time": None
        }

        db.collection("users").document(user_document_slug).set(user_profile_stub)
        return jsonify({"status": "success", "message": "Database profile configured!"}), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        id_token = data.get('idToken')

        if not id_token:
            return jsonify({"status": "error", "message": "Token missing."}), 400

        decoded_token = auth.verify_id_token(id_token, clock_skew_seconds=60)
        uid = decoded_token['uid']
        email = decoded_token.get('email', '').strip().lower()

        session['user_id'] = uid
        session['email'] = email

        return jsonify({"status": "success", "message": "Verified!"}), 200
    except Exception as e:
        print(f"CRITICAL LOGIN ERROR DETECTED: {str(e)}")
        return jsonify({"status": "error", "message": f"Backend Error: {str(e)}"}), 401

@app.route('/welcome')
def welcome():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('welcome.html', email=session['email'])

@app.route('/onboarding')
def onboarding():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('onboarding.html')

@app.route('/submit-onboarding', methods=['POST'])
def submit_onboarding():
    if 'user_id' not in session:
        return redirect(url_for('index'))

    try:
        full_name = request.form.get('full_name')
        chosen_role = request.form.get('job_role')
        exp_level = request.form.get('experience')
        primary_lang = request.form.get('primary_language')
        core_framework = request.form.get('core_framework')

        session['full_name'] = full_name
        session['job_role'] = chosen_role
        session['experience_level'] = exp_level
        session['primary_language'] = primary_lang
        session['core_framework'] = core_framework

        user_email = session.get('email')
        user_document_slug = get_doc_slug(user_email)

        db.collection("users").document(user_document_slug).update({
            "name": full_name,
            "targetRole": chosen_role,
            "skillLevel": exp_level,
            "primaryLanguage": primary_lang,
            "coreFramework": core_framework
        })

        print(f"✅ STRUCTURAL CONTEXT PROFILE ACQUIRED FOR: {full_name}")
        return redirect(url_for('practice_dashboard'))

    except Exception as e:
        print(f"Profile update tracking error exception context: {str(e)}")
        return f"Operational application update error failed: {str(e)}", 500

@app.route('/practice-dashboard')
def practice_dashboard():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('dashboard.html')

# ==========================================
# 🤖 ACTIVE NLP AI CHAT ENGINE ENDPOINTS
# ==========================================

@app.route('/generate-ai-question', methods=['POST'])
def generate_ai_question():
    """Triggered on chat load. Resets Firestore history/count and asks Question 1."""
    try:
        role = session.get('job_role', 'Software Developer')
        tier = session.get('experience_level', 'Intermediate')
        lang = session.get('primary_language', 'Python')
        framework = session.get('core_framework', 'React / Node.js')

        system_prompt = f"""
        You are a highly professional Technical Corporate Recruiter interviewing an MCA graduate candidate.
        Candidate Target Profile Metrics:
        - Job Track: {role}
        - Experience Tier: {tier}
        - Language Baseline: {lang}
        - Framework Eco-system: {framework}

        Task: Generate the very FIRST technical question for this interview session.
        Focus strictly on core technical logic, structural concepts, or database query structures relevant to their stack.
        Keep your message brief and conversational (under 3 sentences). Do not provide options or answers.
        """

        ai_response = generate_with_fallback(system_prompt)

        first_question = ai_response.text

        user_email = session.get('email')
        user_document_slug = get_doc_slug(user_email)

        db.collection("users").document(user_document_slug).update({
            "interview_history": [{"role": "interviewer", "text": first_question}],
            "question_count": 1
        })

        return jsonify({"status": "ongoing", "next_question": first_question, "count": 1})

    except Exception as e:
        return jsonify({"status": "error", "next_question": f"AI Engine Connection Error: {str(e)}"}), 500


@app.route('/process-chat-reply', methods=['POST'])
def process_chat_reply():
    try:
        data = request.get_json()
        user_reply = data.get('message', '').strip()

        user_email = session.get('email')
        user_document_slug = get_doc_slug(user_email)

        user_doc = db.collection("users").document(user_document_slug).get()
        user_data = user_doc.to_dict()
        history = user_data.get("interview_history", [])
        count = user_data.get("question_count", 1)

        role = session.get('job_role', 'Software Developer')
        tier = session.get('experience_level', 'Intermediate')
        lang = session.get('primary_language', 'Python')
        framework = session.get('core_framework', 'React / Node.js')

        history.append({"role": "candidate", "text": user_reply})

        if count >= 10:
            evaluation_prompt = f"""
            You are an expert technical recruiter and engineering manager conducting a placement evaluation for an MCA graduate candidate tracking towards a {tier} {role} position.

            Here is the absolute complete text transcript log of the 10-question interaction:
            {history}

            Task: Perform a deep structural and linguistic text analysis on the candidate's answers.

            1. Identify the key technical topic or area of each question asked, evaluate how well they answered it out of 100, and provide a 1-sentence tip.
            2. Evaluate overall "Communication Skills" out of 100 with a descriptive feedback summary.
            3. Compile a master answer key containing EVERY single question asked during this session along with its ideal technical benchmark response answer.
            4. Provide an actionable step-by-step development roadmap.

            Return your response STRICTLY as a raw JSON payload matching this explicit structure without any markdown code block formatting or wrapper tags:
            {{
                "communication_score": 85,
                "communication_feedback": "Your articulation was clear, but you should avoid using casual filler words during technical definitions.",
                "overall_summary": "A comprehensive summary of their technical readiness for a corporate placement environment.",
                "topic_evaluation": [
                    {{
                        "topic": "Topic Name (e.g., OOPS Concepts)",
                        "score": 80,
                        "status": "Strong / Needs Improvement / Weak",
                        "improvement_tip": "Focus on understanding the practical difference between abstract classes and interfaces."
                    }}
                ],
                "answer_key": [
                    {{
                        "question": "The question string asked by interviewer...",
                        "ideal_answer": "The comprehensive benchmark technical solution or concept standard answer definition goes here."
                    }}
                ],
                "roadmap": [
                    "Review structural OOPS architecture templates weekly.",
                    "Practice hands-on coding scenarios for database indexing configurations daily."
                ]
            }}
            """

            ai_response = generate_with_fallback(evaluation_prompt)

            clean_json_str = ai_response.text.replace("```json", "").replace("```", "").strip()
            try:
                report_data = json.loads(clean_json_str)
            except json.JSONDecodeError:
                report_data = repair_json(clean_json_str, return_objects=True)

            # 🎥 Attach YouTube recommendations to weak/needs-improvement topics
            report_data["topic_evaluation"] = attach_youtube_recommendations(report_data.get("topic_evaluation", []))

            db.collection("users").document(user_document_slug).update({
                "topic_breakdown": report_data.get("topic_evaluation", []),
                "learning_roadmap": report_data.get("roadmap", []),
                "communication": {
                    "score": report_data.get("communication_score", 0),
                    "feedback": report_data.get("communication_feedback", "")
                },
                "interview_history": [],
                "question_count": 0
            })

            db.collection("users").document(user_document_slug).update({
                "session_history": firestore.ArrayUnion([{
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "communication_score": report_data.get("communication_score", 0),
                    "topic_breakdown": report_data.get("topic_evaluation", [])
                }])
            })

            report_data["daily_mcq_enabled"] = db.collection("users").document(user_document_slug).get().to_dict().get("daily_mcq_enabled", False)

            return jsonify({"status": "completed", "report": report_data})

        count += 1

        next_question_prompt = f"""
        Review the interview interaction transcript history accumulated so far: {history}

        You are a corporate recruiter conducting a 10-question placement mock interview for an MCA student targeted for a {tier} {role} stack.
        This request is for Question Number {count} of 10.

        CRITICAL DIRECTION: The candidate's last answer might be brief, incomplete, or they may say they don't know/want to skip.
        Acknowledge this gracefully in exactly 1 brief sentence (e.g., "No problem, let's pivot.").
        Then, you MUST explicitly present the NEXT progressive technical logic, systems design, or query processing question.

        Keep your total response under 4 sentences. Do not supply the solution or code. End your response with a clear question.
        """

        ai_response = generate_with_fallback(next_question_prompt)

        next_question = ai_response.text
        history.append({"role": "interviewer", "text": next_question})

        db.collection("users").document(user_document_slug).update({
            "interview_history": history,
            "question_count": count
        })

        return jsonify({"status": "ongoing", "next_question": next_question, "count": count})

    except Exception as e:
        print(f"CRITICAL EXECUTION FALLBACK EXCEPTION: {str(e)}")
        return jsonify({"status": "error", "next_question": f"AI processing pipeline error: {str(e)}"}), 500


# ==========================================
# 🎙️ SPEECH-TO-TEXT ENDPOINT
# ==========================================
@app.route('/transcribe', methods=['POST'])
def transcribe_audio():
    audio_file = request.files.get('audio')
    if not audio_file:
        return jsonify({"error": "No audio file provided"}), 400

    try:
        audio_bytes = audio_file.read()
        audio_segment = AudioSegment.from_file(io.BytesIO(audio_bytes))
        audio_segment = audio_segment.set_frame_rate(16000).set_channels(1)

        samples = np.array(audio_segment.get_array_of_samples()).astype(np.float32)
        samples /= np.iinfo(audio_segment.array_type).max  # normalize to [-1, 1]

        input_features = stt_processor.feature_extractor(samples, sampling_rate=16000).input_features
        input_tensor = torch.tensor(input_features).to(stt_device)

        with torch.no_grad():
            predicted_ids = stt_model.generate(input_tensor)
        transcript = stt_processor.batch_decode(predicted_ids, skip_special_tokens=True)[0]

        return jsonify({"transcript": transcript})
    except Exception as e:
        print(f"TRANSCRIPTION ERROR: {str(e)}")
        return jsonify({"error": f"Transcription failed: {str(e)}"}), 500


@app.route('/finish-interview-early', methods=['POST'])
def finish_interview_early():
    """Lets the user end the interview early and get feedback on whatever was answered so far."""
    try:
        user_email = session.get('email')
        user_document_slug = get_doc_slug(user_email)

        user_doc = db.collection("users").document(user_document_slug).get()
        user_data = user_doc.to_dict()
        history = user_data.get("interview_history", [])

        role = session.get('job_role', 'Software Developer')
        tier = session.get('experience_level', 'Intermediate')

        answered_count = len([h for h in history if h.get("role") == "candidate"])
        if answered_count == 0:
            return jsonify({"status": "error", "message": "Please answer at least one question before finishing."}), 400

        evaluation_prompt = f"""
        You are an expert technical recruiter and engineering manager conducting a placement evaluation for an MCA graduate candidate tracking towards a {tier} {role} position.

        The candidate chose to end the interview early after answering {answered_count} question(s).
        Here is the transcript log of the questions and answers completed so far:
        {history}

        Task: Perform a deep structural and linguistic text analysis on the candidate's answers so far.

        1. Identify the key technical topic or area of each question asked, evaluate how well they answered it out of 100, and provide a 1-sentence tip.
        2. Evaluate overall "Communication Skills" out of 100 with a descriptive feedback summary, based only on the answers given.
        3. Compile a master answer key containing EVERY question asked so far along with its ideal technical benchmark response answer.
        4. Provide an actionable step-by-step development roadmap, taking into account that this was a partial session.

        Return your response STRICTLY as a raw JSON payload matching this explicit structure without any markdown code block formatting or wrapper tags:
        {{
            "communication_score": 85,
            "communication_feedback": "Your articulation was clear, but you should avoid using casual filler words during technical definitions.",
            "overall_summary": "A comprehensive summary of their technical readiness based on the partial session.",
            "topic_evaluation": [
                {{
                    "topic": "Topic Name (e.g., OOPS Concepts)",
                    "score": 80,
                    "status": "Strong / Needs Improvement / Weak",
                    "improvement_tip": "Focus on understanding the practical difference between abstract classes and interfaces."
                }}
            ],
            "answer_key": [
                {{
                    "question": "The question string asked by interviewer...",
                    "ideal_answer": "The comprehensive benchmark technical solution or concept standard answer definition goes here."
                }}
            ],
            "roadmap": [
                "Review structural OOPS architecture templates weekly.",
                "Practice hands-on coding scenarios for database indexing configurations daily."
            ]
        }}
        """

        ai_response = generate_with_fallback(evaluation_prompt)

        clean_json_str = ai_response.text.replace("```json", "").replace("```", "").strip()
        try:
            report_data = json.loads(clean_json_str)
        except json.JSONDecodeError:
            report_data = repair_json(clean_json_str, return_objects=True)

        # 🎥 Attach YouTube recommendations to weak/needs-improvement topics
        report_data["topic_evaluation"] = attach_youtube_recommendations(report_data.get("topic_evaluation", []))

        db.collection("users").document(user_document_slug).update({
            "topic_breakdown": report_data.get("topic_evaluation", []),
            "learning_roadmap": report_data.get("roadmap", []),
            "communication": {
                "score": report_data.get("communication_score", 0),
                "feedback": report_data.get("communication_feedback", "")
            },
            "interview_history": [],
            "question_count": 0
        })

        db.collection("users").document(user_document_slug).update({
            "session_history": firestore.ArrayUnion([{
                "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "communication_score": report_data.get("communication_score", 0),
                "topic_breakdown": report_data.get("topic_evaluation", [])
            }])
        })

        report_data["daily_mcq_enabled"] = db.collection("users").document(user_document_slug).get().to_dict().get("daily_mcq_enabled", False)

        return jsonify({"status": "completed", "report": report_data})

    except Exception as e:
        print(f"CRITICAL EARLY-FINISH EXCEPTION: {str(e)}")
        return jsonify({"status": "error", "message": f"AI processing error: {str(e)}"}), 500


# ==========================================
# 🧪 TEMPORARY TEST ROUTE — remove once MCQ generation is confirmed working
# ==========================================
@app.route('/test-mcq-gen')
def test_mcq_gen():
    questions = generate_mcq_batch("Software Developer", count=MCQ_QUESTIONS_PER_EMAIL)
    return jsonify(questions)


@app.route('/test-send-daily-mcq')
def test_send_daily_mcq():
    run_daily_mcq_job()
    return jsonify({"status": "done"})


# ==========================================
# 📧 DAILY MCQ: TOGGLE ON/OFF + TIME PREFERENCE
# ==========================================
MCQ_TIME_SLOTS = ["08:00", "10:30", "13:00", "18:00", "20:00", "20:48"]  # 24-hr format: 8 AM, 12 PM, 6 PM, 9 PM
MCQ_QUESTIONS_PER_EMAIL = 7

@app.route('/toggle-daily-mcq', methods=['POST'])
def toggle_daily_mcq():
    try:
        user_email = session.get('email')
        if not user_email:
            return jsonify({"status": "error", "message": "Not logged in."}), 401

        data = request.get_json() or {}
        user_document_slug = get_doc_slug(user_email)
        user_doc = db.collection("users").document(user_document_slug).get()
        user_data = user_doc.to_dict() or {}

        current_state = user_data.get("daily_mcq_enabled", False)
        new_state = not current_state

        update_payload = {"daily_mcq_enabled": new_state}

        # If turning ON, require and store a valid time slot
        if new_state:
            selected_time = data.get("time")
            if selected_time not in MCQ_TIME_SLOTS:
                return jsonify({"status": "error", "message": "Please select a valid time slot."}), 400
            update_payload["daily_mcq_time"] = selected_time

        db.collection("users").document(user_document_slug).update(update_payload)

        # Send a confirmation email right when the user turns it on
        if new_state:
            try:
                role = user_data.get("targetRole") or "Software Developer"
                send_mcq_confirmation_email(user_email, role, update_payload["daily_mcq_time"])
            except Exception as mail_err:
                print(f"⚠️ Failed to send confirmation email: {str(mail_err)}")

        return jsonify({
            "status": "success",
            "daily_mcq_enabled": new_state,
            "daily_mcq_time": update_payload.get("daily_mcq_time", user_data.get("daily_mcq_time"))
        })
    except Exception as e:
        print(f"TOGGLE MCQ ERROR: {str(e)}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route('/mcq-time-slots')
def mcq_time_slots():
    """Lets the frontend fetch the available time options to build the dropdown."""
    return jsonify({"slots": MCQ_TIME_SLOTS})


# ==========================================
# 📧 DAILY MCQ: INTERACTIVE QUIZ PAGE (single page, all questions, no per-click navigation)
# ==========================================
@app.route('/quiz/<uid>')
def quiz_page(uid):
    """Renders all of today's MCQ questions on a single page — works cross-device since it
    only depends on the uid in the URL, not on session/cookies."""
    user_doc = db.collection("users").document(uid).get()
    user_data = user_doc.to_dict() or {}
    last_batch = user_data.get("last_mcq_batch", [])
    role = user_data.get("targetRole", "Software Developer")
    return render_template('quiz.html', uid=uid, questions=last_batch, role=role)


@app.route('/api/mcq-answer', methods=['POST'])
def api_mcq_answer():
    """Called via AJAX from the quiz page when an option is clicked. Returns JSON so the
    page can color the button instantly instead of navigating to a new page."""
    try:
        data = request.get_json()
        uid = data.get('uid')
        qidx = int(data.get('qidx'))
        choice = data.get('choice')

        user_doc = db.collection("users").document(uid).get()
        user_data = user_doc.to_dict() or {}
        last_batch = user_data.get("last_mcq_batch", [])

        if qidx >= len(last_batch):
            return jsonify({"status": "error", "message": "Question not found."}), 400

        question_data = last_batch[qidx]
        correct = question_data.get("correct_answer")
        is_correct = (choice == correct)

        response_record = {
            "question": question_data.get("question"),
            "chosen": choice,
            "correct_answer": correct,
            "was_correct": is_correct,
            "answered_at": firestore.SERVER_TIMESTAMP
        }
        db.collection("users").document(uid).collection("mcq_responses").add(response_record)

        return jsonify({"status": "success", "was_correct": is_correct, "correct_answer": correct})
    except Exception as e:
        print(f"MCQ ANSWER API ERROR: {str(e)}")
        return jsonify({"status": "error", "message": str(e)}), 500


# ==========================================
# 🗺️ ROADMAP + YOUTUBE RECOMMENDATIONS PAGE
# ==========================================
@app.route('/roadmap')
def roadmap_page():
    """Renders the latest roadmap steps plus YouTube video recommendations
    attached to weak / needs-improvement topics from the most recent evaluation."""
    if 'user_id' not in session:
        return redirect(url_for('index'))

    user_email = session.get('email')
    user_document_slug = get_doc_slug(user_email)
    user_doc = db.collection("users").document(user_document_slug).get()
    user_data = user_doc.to_dict() or {}

    topics = user_data.get("topic_breakdown", [])
    roadmap_steps = user_data.get("learning_roadmap", [])

    return render_template('roadmap.html', topics=topics, roadmap=roadmap_steps)


# ==========================================
# 📊 COMBINED PROGRESS: INTERVIEW + MCQ
# ==========================================
@app.route('/progress')
def get_progress():
    if 'user_id' not in session:
        return jsonify({"status": "error", "message": "Not logged in."}), 401
    try:
        user_email = session.get('email')
        user_document_slug = get_doc_slug(user_email)
        user_doc = db.collection("users").document(user_document_slug).get()
        user_data = user_doc.to_dict() or {}

        session_history = user_data.get("session_history", [])

        mcq_docs = db.collection("users").document(user_document_slug).collection("mcq_responses").stream()
        mcq_list = [d.to_dict() for d in mcq_docs]
        total_mcq = len(mcq_list)
        correct_mcq = len([m for m in mcq_list if m.get("was_correct")])
        mcq_accuracy = round((correct_mcq / total_mcq) * 100, 1) if total_mcq > 0 else 0

        avg_communication = 0
        if session_history:
            avg_communication = round(
                sum(s.get("communication_score", 0) for s in session_history) / len(session_history), 1
            )

        # 📈 Bucket MCQ responses by day so the dashboard can chart accuracy over time
        daily_mcq = defaultdict(lambda: {"total": 0, "correct": 0})
        for m in mcq_list:
            ts = m.get("answered_at")
            if ts is None:
                continue
            try:
                date_str = ts.strftime("%Y-%m-%d")
            except AttributeError:
                continue
            daily_mcq[date_str]["total"] += 1
            if m.get("was_correct"):
                daily_mcq[date_str]["correct"] += 1

        mcq_daily_accuracy = [
            {
                "date": d,
                "accuracy": round((v["correct"] / v["total"]) * 100, 1) if v["total"] else 0
            }
            for d, v in sorted(daily_mcq.items())
        ]

        return jsonify({
            "status": "success",
            "interview_sessions_count": len(session_history),
            "avg_communication_score": avg_communication,
            "session_history": session_history,
            "mcq_total": total_mcq,
            "mcq_correct": correct_mcq,
            "mcq_accuracy": mcq_accuracy,
            "mcq_daily_accuracy": mcq_daily_accuracy
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ==========================================
# ⏰ START THE BACKGROUND SCHEDULER
# ==========================================
if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not app.debug:
    scheduler = BackgroundScheduler()
    scheduler.add_job(scheduled_mcq_check, 'cron', minute='*', misfire_grace_time=120, coalesce=True)  # checks every minute, tolerant of slight delays
    scheduler.start()
    print("⏰ Scheduler started")


@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({"status": "success", "message": "Logged out."}), 200

if __name__ == '__main__':
    app.run(debug=True, port=5000, use_reloader=False)