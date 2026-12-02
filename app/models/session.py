from datetime import datetime
from app.extensions import db


class Kiosk(db.Model):
    __tablename__ = "kiosks"
    id = db.Column(db.Integer, primary_key=True)
    facility_id = db.Column(db.Integer, db.ForeignKey("facilities.id"), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"))
    kiosk_code = db.Column(db.String(50), unique=True, nullable=False)
    label = db.Column(db.String(200))
    location_description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    last_heartbeat = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Session(db.Model):
    __tablename__ = "sessions"
    id = db.Column(db.Integer, primary_key=True)
    kiosk_id = db.Column(db.Integer, db.ForeignKey("kiosks.id"), nullable=False)
    session_token = db.Column(db.String(100), unique=True, nullable=False)
    patient_identifier = db.Column(db.String(100))
    patient_name_given = db.Column(db.String(100))
    status = db.Column(
        db.Enum("active", "waiting", "in_consultation", "completed", "abandoned"),
        default="active",
    )
    communication_mode = db.Column(
        db.Enum("sign_language", "text", "mixed"), default="sign_language"
    )
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    assigned_practitioner_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"))
    priority = db.Column(
        db.Enum("routine", "urgent", "emergency"), default="routine"
    )

    kiosk = db.relationship("Kiosk", lazy="joined")
    department = db.relationship("Department", lazy="joined")
    practitioner = db.relationship("User", foreign_keys=[assigned_practitioner_id], lazy="joined")
    symptoms = db.relationship("SymptomCollection", backref="session", cascade="all, delete-orphan")
    messages = db.relationship(
        "Message", backref="session", order_by="Message.created_at", cascade="all, delete-orphan"
    )
    summary = db.relationship(
        "ConsultationSummary", backref="session", uselist=False, cascade="all, delete-orphan"
    )


class SymptomCollection(db.Model):
    __tablename__ = "symptom_collection"
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("sessions.id"), nullable=False)
    question_key = db.Column(db.String(100), nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    answer_text = db.Column(db.Text)
    answer_source = db.Column(
        db.Enum("sign_recognition", "text_input", "chatbot_selection"),
        default="text_input",
    )
    confidence_score = db.Column(db.Numeric(5, 4))
    requires_clarification = db.Column(db.Boolean, default=False)
    collected_at = db.Column(db.DateTime, default=datetime.utcnow)


class Message(db.Model):
    __tablename__ = "messages"
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("sessions.id"), nullable=False)
    direction = db.Column(
        db.Enum("patient_to_practitioner", "practitioner_to_patient", "system"),
        nullable=False,
    )
    content_type = db.Column(
        db.Enum("text", "sign_translation", "sign_video", "audio", "structured_summary"),
        default="text",
    )
    content = db.Column(db.Text, nullable=False)
    raw_sign_data = db.Column(db.JSON)
    confidence_score = db.Column(db.Numeric(5, 4))
    is_flagged = db.Column(db.Boolean, default=False)
    flag_reason = db.Column(db.String(255))
    sender_user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ConsultationSummary(db.Model):
    __tablename__ = "consultation_summaries"
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("sessions.id"), unique=True, nullable=False)
    practitioner_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    chief_complaint = db.Column(db.Text)
    reported_symptoms = db.Column(db.Text)
    pain_location = db.Column(db.String(200))
    symptom_duration = db.Column(db.String(100))
    current_medications = db.Column(db.Text)
    known_allergies = db.Column(db.Text)
    additional_notes = db.Column(db.Text)
    summary_status = db.Column(
        db.Enum("draft", "reviewed", "finalised"), default="draft"
    )
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime)


class SignVocabulary(db.Model):
    __tablename__ = "sign_vocabulary"
    id = db.Column(db.Integer, primary_key=True)
    sign_label = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    category = db.Column(
        db.Enum(
            "greeting",
            "symptom",
            "body_part",
            "medication",
            "question",
            "response",
            "emergency",
            "other",
        ),
        default="other",
    )
    example_sentence = db.Column(db.Text)
    is_validated = db.Column(db.Boolean, default=False)
    validated_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    added_at = db.Column(db.DateTime, default=datetime.utcnow)


class SignResponse(db.Model):
    __tablename__ = "sign_responses"
    id = db.Column(db.Integer, primary_key=True)
    label = db.Column(db.String(200), nullable=False)
    text_content = db.Column(db.Text, nullable=False)
    video_url = db.Column(db.String(500))
    category = db.Column(db.String(100))
    is_approved = db.Column(db.Boolean, default=False)
    approved_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class AuditLog(db.Model):
    __tablename__ = "audit_log"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    session_id = db.Column(db.Integer, db.ForeignKey("sessions.id"))
    action = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
