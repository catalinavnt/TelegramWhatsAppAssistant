import unittest
from unittest.mock import patch

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

load_dotenv()

from app.database.database import Base
from app.database.models import Contact, Conversation, Lead, Message
from app.services import chat_service as chat

with patch.object(Base.metadata, "create_all"):
    from app.main import reset_conversation


class ChatFlowTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)

        self.db = Session(engine, autoflush=False)
        self.addCleanup(self.db.close)

        self.phone = "1001"
        contact = Contact(phone=self.phone)
        self.db.add(contact)
        self.db.flush()
        self.contact_id = contact.id

        conversation = Conversation(contact_id=self.contact_id)
        self.db.add(conversation)
        self.db.flush()
        self.old_id = conversation.id

        self.db.add(
            Message(
                conversation_id=self.old_id,
                role="user",
                content="Old request",
            )
        )
        self.db.commit()

    def test_pricing_question_takes_priority_over_incomplete_lead(self):
        self.db.add(
            Lead(
                contact_id=self.contact_id,
                service="chatbot",
                followup_attempts_by_field={"budget": 1},
            )
        )
        self.db.commit()

        question = "How much does a standard chatbot cost?"

        with (
            patch.object(chat, "detect_intent", return_value="knowledge"),
            patch.object(
                chat,
                "answer_with_rag",
                return_value="Pricing from the knowledge base",
            ) as rag,
            patch.object(chat, "extract_lead_data") as extract,
            patch.object(chat, "generate_lead_followup") as followup,
        ):
            result = chat.process_message(self.db, self.phone, question)

        self.assertEqual(
            result,
            ("Pricing from the knowledge base", "knowledge", "active"),
        )
        rag.assert_called_once_with(question=question)
        extract.assert_not_called()
        followup.assert_not_called()

        lead = self.db.query(Lead).one()
        self.assertEqual(lead.service, "chatbot")
        self.assertEqual(lead.followup_attempts_by_field, {"budget": 1})

    def test_reset_starts_one_new_conversation_with_empty_history(self):
        reset_conversation(conversation_id=self.old_id, db=self.db)

        with (
            patch.object(chat, "detect_intent", return_value="general") as detect,
            patch.object(chat, "generate_response", return_value="Hello!") as generate,
        ):
            chat.process_message(self.db, self.phone, "Hi")

            detect.assert_called_once_with(message="Hi", history=[])
            generate.assert_called_once_with(
                [{"role": "user", "content": "Hi"}]
            )

            chat.process_message(self.db, self.phone, "Thanks")

        old, new = self.db.query(Conversation).order_by(Conversation.id).all()

        self.assertEqual(old.id, self.old_id)
        self.assertEqual(old.status, "closed")
        self.assertNotEqual(new.id, self.old_id)
        self.assertEqual(new.status, "active")
        self.assertEqual(new.contact_id, self.contact_id)
        self.assertEqual([msg.content for msg in old.messages], ["Old request"])

        self.assertEqual(
            detect.call_args.kwargs["history"],
            [
                {"role": "user", "content": "Hi"},
                {"role": "assistant", "content": "Hello!"},
            ],
        )