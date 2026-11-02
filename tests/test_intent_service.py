from app.services.intent_service import detect_intent


TEST_CASES = [
    # GENERAL
    ("Salut", "general"),
    ("Ce faci?", "general"),
    ("Tell me a joke.", "general"),

    # FAQ
    ("Ce servicii oferiti?", "faq"),
    ("Cat costa serviciile voastre?", "faq"),
    ("Faceti si magazine online?", "faq"),
    ("Do you offer chatbot development?", "faq"),
    ("Care este politica de retur?", "faq"),

    # LEAD
    ("Vreau un chatbot pentru firma mea.", "lead"),
    ("Am nevoie de un website.", "lead"),
    ("As dori o oferta pentru un magazin online.", "lead"),
    ("Ma intereseaza sa implementez un chatbot.", "lead"),
    ("Caut o solutie pentru automatizarea suportului.", "lead"),
    ("Avem nevoie sa automatizam raspunsurile clientilor.", "lead"),
    ("I need a chatbot for my company.", "lead"),
    ("We are looking for someone to build our website.", "lead"),
    ("Could you prepare a quote for an ecommerce site?", "lead"),

    # HUMAN
    ("Vreau sa vorbesc cu un operator.", "human_agent"),
    ("Pot discuta cu cineva din echipa?", "human_agent"),
    ("As prefera sa vorbesc cu o persoana.", "human_agent"),
    ("I want to speak to a human.", "human_agent"),
    ("Can somebody from sales contact me?", "human_agent"),
]


def test_intents():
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