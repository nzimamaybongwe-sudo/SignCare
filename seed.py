import uuid
from app import create_app
from app.extensions import db
from app.models import (
    User,
    SignVocabulary,
    SignResponse,
    Session,
    SymptomCollection,
    Message,
    ConsultationSummary,
)

app = create_app()


def seed():
    with app.app_context():
        print("Seeding SignCare database...")

        # 1. Demo Practitioners & Admin
        if not User.query.filter_by(email="practitioner@signcare.sz").first():
            doc = User(
                facility_id=1,
                department_id=1,
                email="practitioner@signcare.sz",
                first_name="Dr. Sipho",
                last_name="Dlamini",
                role="practitioner",
                profession="Medical Officer (OPD)",
                is_active=True,
            )
            doc.set_password("password123")
            db.session.add(doc)

        if not User.query.filter_by(email="admin@signcare.sz").first():
            admin = User(
                facility_id=1,
                department_id=1,
                email="admin@signcare.sz",
                first_name="Thandiwe",
                last_name="Nkosi",
                role="facility_admin",
                profession="Facility Accessibility Coordinator",
                is_active=True,
            )
            admin.set_password("password123")
            db.session.add(admin)

        db.session.flush()

        # 2. Validated Sign-Language Vocabulary (Starter Set)
        vocab_items = [
            ("HELLO", "Standard greeting sign", "greeting", "Hello, I need help."),
            ("PAIN", "Indicates physical pain or discomfort", "symptom", "I have pain here."),
            ("FEVER", "High temperature / feeling hot", "symptom", "I have had a fever since yesterday."),
            ("HEADACHE", "Pain in the head area", "symptom", "My head hurts."),
            ("STOMACH", "Abdominal / stomach area", "body_part", "My stomach hurts."),
            ("CHEST", "Chest / breathing area", "body_part", "I feel tightness in my chest."),
            ("MEDICINE", "Current medication or prescription", "medication", "I am taking medicine."),
            ("ALLERGY", "Allergic reaction or sensitivity", "medication", "I have an allergy."),
            ("HELP_URGENT", "Immediate assistance required", "emergency", "I need urgent help now."),
            ("THANK_YOU", "Expression of gratitude", "greeting", "Thank you."),
        ]
        for label, desc, cat, ex in vocab_items:
            if not SignVocabulary.query.filter_by(sign_label=label).first():
                db.session.add(
                    SignVocabulary(
                        sign_label=label,
                        description=desc,
                        category=cat,
                        example_sentence=ex,
                        is_validated=True,
                    )
                )

        # 3. Approved Practitioner Sign Responses
        responses = [
            ("Please wait in the OPD waiting area", "Please take a seat in the OPD waiting area. A nurse will call you shortly.", "Queue"),
            ("Do you have any allergies?", "Do you have any allergies to medication or food?", "Triage"),
            ("Please show where it hurts", "Please point to or sign where you feel the pain most strongly.", "Triage"),
            ("A sign-language interpreter is on the way", "We have requested a qualified sign-language interpreter to join your consultation.", "Support"),
            ("Take this prescription to the pharmacy", "Your consultation is complete. Please take your prescription to the hospital pharmacy.", "Discharge"),
        ]
        for label, text_content, cat in responses:
            if not SignResponse.query.filter_by(label=label).first():
                db.session.add(
                    SignResponse(
                        label=label,
                        text_content=text_content,
                        category=cat,
                        is_approved=True,
                    )
                )

        # 4. Sample Patient Session for immediate demo
        if Session.query.count() == 0:
            s = Session(
                kiosk_id=1,
                department_id=1,
                session_token=f"SC-{uuid.uuid4().hex[:8].upper()}",
                patient_name_given="Sibusiso Mamba",
                status="waiting",
                communication_mode="sign_language",
                priority="urgent",
            )
            db.session.add(s)
            db.session.flush()

            db.session.add(
                ConsultationSummary(
                    session_id=s.id,
                    chief_complaint="Fever / Chills & Headache",
                    pain_location="Head / Neck",
                    symptom_duration="2-3 Days Ago",
                    current_medications="None",
                    known_allergies="No Known Allergies",
                    summary_status="draft",
                )
            )
            db.session.add(
                SymptomCollection(
                    session_id=s.id,
                    question_key="chief_complaint",
                    question_text="What brings you to the hospital today?",
                    answer_text="Fever / Chills & Headache",
                    answer_source="sign_recognition",
                    confidence_score=0.9100,
                    requires_clarification=False,
                )
            )
            db.session.add(
                Message(
                    session_id=s.id,
                    direction="patient_to_practitioner",
                    content_type="sign_translation",
                    content="HELLO — HEADACHE — FEVER (2 days)",
                    confidence_score=0.8900,
                    is_flagged=False,
                )
            )
            db.session.add(
                Message(
                    session_id=s.id,
                    direction="patient_to_practitioner",
                    content_type="sign_translation",
                    content="DIZZY_WHEN_STANDING",
                    confidence_score=0.6200,
                    is_flagged=True,
                    flag_reason="Low sign-recognition confidence (62%) — please verify with patient",
                )
            )

        db.session.commit()
        print("Seed completed!")
        print("Practitioner Login: practitioner@signcare.sz / password123")
        print("Admin Login:        admin@signcare.sz / password123")


if __name__ == "__main__":
    seed()
