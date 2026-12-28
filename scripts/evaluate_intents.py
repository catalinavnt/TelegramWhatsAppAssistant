from dotenv import load_dotenv

load_dotenv()

from app.services.intent_service import detect_intent

TEST_CASES = [
    # General
    ("Hello!", "general"),
    ("How are you?", "general"),
    ("Thanks for the information.", "general"),

    # Out of scope
    ("Tell me a joke.", "out_of_scope"),

    # Knowledge
    ("What services do you offer?", "knowledge"),
    ("How much do your services cost?", "knowledge"),
    ("Do you build online stores?", "knowledge"),
    ("Do you offer chatbot development?", "knowledge"),
    ("What is your refund policy?", "knowledge"),

    # Lead
    ("I need a chatbot for my business.", "lead"),
    ("I need a website for my company.", "lead"),
    ("I'd like a quote for an online store.", "lead"),
    ("I'm interested in setting up a chatbot for my business.", "lead"),
    ("I'm looking for a way to automate customer support.", "lead"),
    ("We need help automating replies to customers.", "lead"),
    ("We're looking for someone to build our website.", "lead"),
    ("Could you prepare a quote for an ecommerce site?", "lead"),

    # Human agent
    ("I'd like to speak to a support agent.", "human_agent"),
    ("Can I talk to someone on your team?", "human_agent"),
    ("I'd prefer to speak with a person.", "human_agent"),
    ("I want to speak to a human.", "human_agent"),
    ("Can someone from sales contact me?", "human_agent"),
]

def main():
    failures = []

    for message, expected in TEST_CASES:
        actual = detect_intent(
            message=message,
            history=[]
        )

        print(
            f"{message!r} -> "
            f"expected={expected}, actual={actual}"
        )

        if actual != expected:
            failures.append(
                {
                    "message": message,
                    "expected": expected,
                    "actual": actual,
                }
            )

    assert not failures, f"Intent failures: {failures}"

if __name__ == "__main__":
    main()