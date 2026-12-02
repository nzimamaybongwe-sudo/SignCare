from datetime import datetime
from flask import Blueprint, render_template, request, jsonify, abort
from flask_login import login_required, current_user
from app.extensions import db
from app.models import (
    Session,
    Message,
    ConsultationSummary,
    SignVocabulary,
    SignResponse,
    AuditLog,
    User,
    Kiosk,
)

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
@login_required
def index():
    sessions = (
        Session.query.order_by(
            db.case(
                (Session.priority == "emergency", 1),
                (Session.priority == "urgent", 2),
                else_=3,
            ),
            Session.started_at.desc(),
        )
        .limit(50)
        .all()
    )
    sign_responses = SignResponse.query.filter_by(is_approved=True).all()
    return render_template(
        "dashboard/index.html",
        sessions=sessions,
        sign_responses=sign_responses,
    )


@dashboard_bp.route("/api/sessions")
@login_required
def list_sessions():
    sessions = (
        Session.query.order_by(
            db.case(
                (Session.priority == "emergency", 1),
                (Session.priority == "urgent", 2),
                else_=3,
            ),
            Session.started_at.desc(),
        )
        .limit(50)
        .all()
    )
    data = []
    for s in sessions:
        flagged_count = sum(1 for m in s.messages if m.is_flagged)
        data.append(
            {
                "id": s.id,
                "session_token": s.session_token,
                "patient_name": s.patient_name_given or "Anonymous Patient",
                "status": s.status,
                "priority": s.priority,
                "department": s.department.name if s.department else "OPD",
                "kiosk": s.kiosk.label if s.kiosk else "Kiosk",
                "started_at": s.started_at.strftime("%H:%M"),
                "flagged_count": flagged_count,
                "chief_complaint": s.summary.chief_complaint if s.summary else None,
            }
        )
    return jsonify({"success": True, "sessions": data})


@dashboard_bp.route("/api/session/<int:session_id>")
@login_required
def get_session_detail(session_id):
    s = Session.query.get_or_404(session_id)
    return jsonify(
        {
            "success": True,
            "session": {
                "id": s.id,
                "session_token": s.session_token,
                "patient_name": s.patient_name_given or "Anonymous Patient",
                "status": s.status,
                "priority": s.priority,
                "communication_mode": s.communication_mode,
                "department": s.department.name if s.department else "OPD",
                "started_at": s.started_at.strftime("%Y-%m-%d %H:%M"),
            },
            "summary": {
                "chief_complaint": s.summary.chief_complaint if s.summary else "",
                "pain_location": s.summary.pain_location if s.summary else "",
                "symptom_duration": s.summary.symptom_duration if s.summary else "",
                "current_medications": s.summary.current_medications if s.summary else "",
                "known_allergies": s.summary.known_allergies if s.summary else "",
                "additional_notes": s.summary.additional_notes if s.summary else "",
                "summary_status": s.summary.summary_status if s.summary else "draft",
            },
            "symptoms": [
                {
                    "question_text": sym.question_text,
                    "answer_text": sym.answer_text,
                    "answer_source": sym.answer_source,
                    "confidence_score": float(sym.confidence_score) if sym.confidence_score else None,
                    "requires_clarification": sym.requires_clarification,
                }
                for sym in s.symptoms
            ],
            "messages": [
                {
                    "id": m.id,
                    "direction": m.direction,
                    "content_type": m.content_type,
                    "content": m.content,
                    "confidence_score": float(m.confidence_score) if m.confidence_score else None,
                    "is_flagged": m.is_flagged,
                    "flag_reason": m.flag_reason,
                    "created_at": m.created_at.strftime("%H:%M:%S"),
                }
                for m in s.messages
            ],
        }
    )


@dashboard_bp.route("/api/session/<int:session_id>/claim", methods=["POST"])
@login_required
def claim_session(session_id):
    s = Session.query.get_or_404(session_id)
    s.assigned_practitioner_id = current_user.id
    s.status = "in_consultation"
    db.session.add(
        Message(
            session_id=s.id,
            direction="system",
            content_type="text",
            content=f"{current_user.full_name} ({current_user.profession or 'Practitioner'}) has joined the consultation.",
        )
    )
    db.session.commit()
    return jsonify({"success": True, "message": "Session claimed."})


@dashboard_bp.route("/api/session/<int:session_id>/reply", methods=["POST"])
@login_required
def reply_to_patient(session_id):
    s = Session.query.get_or_404(session_id)
    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()
    content_type = data.get("content_type") or "text"

    if not content:
        return jsonify({"success": False, "message": "Reply content is required."}), 400

    msg = Message(
        session_id=s.id,
        direction="practitioner_to_patient",
        content_type=content_type,
        content=content,
        sender_user_id=current_user.id,
    )
    if s.status in ("active", "waiting"):
        s.status = "in_consultation"
        s.assigned_practitioner_id = current_user.id

    db.session.add(msg)
    db.session.commit()
    return jsonify({"success": True, "message_id": msg.id}), 201


@dashboard_bp.route("/api/session/<int:session_id>/complete", methods=["POST"])
@login_required
def complete_session(session_id):
    s = Session.query.get_or_404(session_id)
    data = request.get_json(silent=True) or {}
    s.status = "completed"
    s.completed_at = datetime.utcnow()

    if s.summary:
        s.summary.additional_notes = data.get("additional_notes", s.summary.additional_notes)
        s.summary.summary_status = "finalised"
        s.summary.practitioner_id = current_user.id
        s.summary.reviewed_at = datetime.utcnow()

    db.session.add(
        AuditLog(
            user_id=current_user.id,
            session_id=s.id,
            action="SESSION_COMPLETED",
            description=f"Consultation {s.session_token} finalised.",
            ip_address=request.remote_addr,
        )
    )
    db.session.commit()
    return jsonify({"success": True, "message": "Consultation finalised."})


@dashboard_bp.route("/vocabulary")
@login_required
def vocabulary():
    vocab = SignVocabulary.query.order_by(SignVocabulary.category, SignVocabulary.sign_label).all()
    responses = SignResponse.query.order_by(SignResponse.category, SignResponse.label).all()
    return render_template("dashboard/vocabulary.html", vocab=vocab, responses=responses)


@dashboard_bp.route("/api/vocabulary", methods=["POST"])
@login_required
def add_vocabulary():
    data = request.get_json(silent=True) or {}
    label = (data.get("sign_label") or "").strip()
    if not label:
        return jsonify({"success": False, "message": "Sign label is required."}), 400
    item = SignVocabulary(
        sign_label=label,
        description=data.get("description") or "",
        category=data.get("category") or "other",
        example_sentence=data.get("example_sentence") or "",
        is_validated=True,
        validated_by=current_user.id,
    )
    db.session.add(item)
    db.session.commit()
    return jsonify({"success": True, "id": item.id}), 201


@dashboard_bp.route("/admin")
@login_required
def admin_panel():
    if current_user.role not in ("system_admin", "facility_admin"):
        abort(403)
    users = User.query.order_by(User.created_at.desc()).all()
    kiosks = Kiosk.query.all()
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(50).all()
    return render_template("dashboard/admin.html", users=users, kiosks=kiosks, logs=logs)


@dashboard_bp.route("/api/users", methods=["POST"])
@login_required
def create_staff():
    if current_user.role not in ("system_admin", "facility_admin"):
        return jsonify({"success": False, "message": "Forbidden"}), 403
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or len(password) < 6:
        return jsonify({"success": False, "message": "Valid email and password (6+ chars) required."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"success": False, "message": "Email already exists."}), 409

    u = User(
        facility_id=current_user.facility_id or 1,
        department_id=1,
        email=email,
        first_name=(data.get("first_name") or "").strip(),
        last_name=(data.get("last_name") or "").strip(),
        role=data.get("role") or "practitioner",
        profession=(data.get("profession") or "Clinician").strip(),
        is_active=True,
    )
    u.set_password(password)
    db.session.add(u)
    db.session.add(
        AuditLog(
            user_id=current_user.id,
            action="STAFF_CREATED",
            description=f"Created staff account {email} ({u.role})",
            ip_address=request.remote_addr,
        )
    )
    db.session.commit()
    return jsonify({"success": True, "id": u.id}), 201
