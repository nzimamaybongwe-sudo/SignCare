import uuid
from datetime import datetime
from flask import Blueprint, render_template, request, jsonify
from app.extensions import db
from app.models import (
    Kiosk,
    Department,
    Session,
    SymptomCollection,
    Message,
    ConsultationSummary,
    SignVocabulary,
    AuditLog,
)

kiosk_bp = Blueprint("kiosk", __name__)

STRUCTURED_QUESTIONS = [
    {
        "key": "chief_complaint",
        "text": "What brings you to the hospital today?",
        "quick_options": ["Fever / Chills", "Headache", "Chest Pain", "Stomach Pain", "Injury / Wound", "Check-up"],
    },
    {
        "key": "pain_location",
        "text": "Where are you experiencing pain or discomfort?",
        "quick_options": ["Head / Neck", "Chest", "Abdomen", "Back", "Arm / Leg", "No Pain"],
    },
    {
        "key": "symptom_duration",
        "text": "When did the symptoms begin?",
        "quick_options": ["Today", "Yesterday", "2-3 Days Ago", "Over a Week Ago"],
    },
    {
        "key": "current_medications",
        "text": "Are you currently taking any medication?",
        "quick_options": ["None", "Painkillers", "Blood Pressure Meds", "Diabetes Meds", "Not Sure"],
    },
    {
        "key": "known_allergies",
        "text": "Do you have any known allergies?",
        "quick_options": ["No Known Allergies", "Penicillin", "Food Allergy", "Not Sure"],
    },
]


@kiosk_bp.route("/")
def index():
    kiosks = Kiosk.query.filter_by(is_active=True).all()
    departments = Department.query.filter_by(is_active=True).all()
    vocab = SignVocabulary.query.filter_by(is_validated=True).order_by(SignVocabulary.category).all()
    return render_template(
        "kiosk/index.html",
        kiosks=kiosks,
        departments=departments,
        questions=STRUCTURED_QUESTIONS,
        vocab=vocab,
    )


@kiosk_bp.route("/api/session/start", methods=["POST"])
def start_session():
    data = request.get_json(silent=True) or {}
    kiosk_id = data.get("kiosk_id") or 1
    department_id = data.get("department_id") or 1
    patient_name = (data.get("patient_name") or "").strip() or "Anonymous Patient"
    mode = data.get("communication_mode") or "sign_language"

    token = f"SC-{uuid.uuid4().hex[:10].upper()}"
    session_obj = Session(
        kiosk_id=kiosk_id,
        department_id=department_id,
        session_token=token,
        patient_name_given=patient_name,
        communication_mode=mode,
        status="active",
        priority="routine",
    )
    db.session.add(session_obj)
    db.session.flush()

    summary = ConsultationSummary(session_id=session_obj.id, summary_status="draft")
    db.session.add(summary)
    db.session.add(
        Message(
            session_id=session_obj.id,
            direction="system",
            content_type="text",
            content="Welcome to SignCare. You may use sign language, quick buttons, or text to communicate. SignCare assists communication and does not replace clinical judgement.",
        )
    )
    db.session.add(
        AuditLog(
            session_id=session_obj.id,
            action="SESSION_STARTED",
            description=f"Kiosk session {token} started.",
            ip_address=request.remote_addr,
        )
    )
    db.session.commit()

    return jsonify({"success": True, "session_token": token, "session_id": session_obj.id}), 201


@kiosk_bp.route("/api/session/<token>/symptom", methods=["POST"])
def save_symptom(token):
    session_obj = Session.query.filter_by(session_token=token).first_or_404()
    data = request.get_json(silent=True) or {}

    question_key = data.get("question_key")
    question_text = data.get("question_text") or ""
    answer_text = (data.get("answer_text") or "").strip()
    answer_source = data.get("answer_source") or "chatbot_selection"
    confidence = data.get("confidence_score")

    if not question_key or not answer_text:
        return jsonify({"success": False, "message": "question_key and answer_text are required."}), 400

    requires_clarification = confidence is not None and float(confidence) < 0.70

    entry = SymptomCollection(
        session_id=session_obj.id,
        question_key=question_key,
        question_text=question_text,
        answer_text=answer_text,
        answer_source=answer_source,
        confidence_score=confidence,
        requires_clarification=requires_clarification,
    )
    db.session.add(entry)

    # Update structured consultation summary
    summary = session_obj.summary or ConsultationSummary(session_id=session_obj.id)
    if question_key == "chief_complaint":
        summary.chief_complaint = answer_text
    elif question_key == "pain_location":
        summary.pain_location = answer_text
    elif question_key == "symptom_duration":
        summary.symptom_duration = answer_text
    elif question_key == "current_medications":
        summary.current_medications = answer_text
    elif question_key == "known_allergies":
        summary.known_allergies = answer_text
    db.session.add(summary)

    db.session.add(
        Message(
            session_id=session_obj.id,
            direction="patient_to_practitioner",
            content_type="sign_translation" if answer_source == "sign_recognition" else "text",
            content=f"[{question_key.replace('_', ' ').title()}] {answer_text}",
            confidence_score=confidence,
            is_flagged=requires_clarification,
            flag_reason="Low sign-recognition confidence (<70%)" if requires_clarification else None,
        )
    )
    db.session.commit()

    return jsonify({"success": True, "requires_clarification": requires_clarification})


@kiosk_bp.route("/api/session/<token>/message", methods=["POST"])
def send_patient_message(token):
    session_obj = Session.query.filter_by(session_token=token).first_or_404()
    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()
    content_type = data.get("content_type") or "text"
    confidence = data.get("confidence_score")
    raw_sign_data = data.get("raw_sign_data")

    if not content:
        return jsonify({"success": False, "message": "Message content is required."}), 400

    is_flagged = confidence is not None and float(confidence) < 0.70

    msg = Message(
        session_id=session_obj.id,
        direction="patient_to_practitioner",
        content_type=content_type,
        content=content,
        raw_sign_data=raw_sign_data,
        confidence_score=confidence,
        is_flagged=is_flagged,
        flag_reason="Uncertain sign translation — practitioner verification recommended" if is_flagged else None,
    )
    if session_obj.status == "active":
        session_obj.status = "waiting"

    db.session.add(msg)
    db.session.commit()

    return jsonify({"success": True, "message_id": msg.id, "is_flagged": is_flagged}), 201


@kiosk_bp.route("/api/session/<token>/messages", methods=["GET"])
def get_messages(token):
    session_obj = Session.query.filter_by(session_token=token).first_or_404()
    msgs = [
        {
            "id": m.id,
            "direction": m.direction,
            "content_type": m.content_type,
            "content": m.content,
            "confidence_score": float(m.confidence_score) if m.confidence_score is not None else None,
            "is_flagged": m.is_flagged,
            "created_at": m.created_at.strftime("%H:%M:%S"),
        }
        for m in session_obj.messages
    ]
    return jsonify(
        {
            "success": True,
            "status": session_obj.status,
            "priority": session_obj.priority,
            "messages": msgs,
        }
    )


@kiosk_bp.route("/api/session/<token>/escalate", methods=["POST"])
def escalate_emergency(token):
    session_obj = Session.query.filter_by(session_token=token).first_or_404()
    session_obj.priority = "emergency"
    session_obj.status = "waiting"

    db.session.add(
        Message(
            session_id=session_obj.id,
            direction="patient_to_practitioner",
            content_type="text",
            content="URGENT: Patient requested immediate human assistance / emergency escalation.",
            is_flagged=True,
            flag_reason="Emergency escalation triggered at kiosk",
        )
    )
    db.session.add(
        AuditLog(
            session_id=session_obj.id,
            action="EMERGENCY_ESCALATION",
            description=f"Session {token} escalated to emergency.",
            ip_address=request.remote_addr,
        )
    )
    db.session.commit()
    return jsonify({"success": True, "message": "Emergency alert sent to healthcare practitioners."})


@kiosk_bp.route("/api/session/<token>/submit", methods=["POST"])
def submit_to_practitioner(token):
    session_obj = Session.query.filter_by(session_token=token).first_or_404()
    if session_obj.status == "active":
        session_obj.status = "waiting"
    db.session.commit()
    return jsonify({"success": True, "message": "Communication summary sent to practitioner queue."})
