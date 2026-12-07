
"""Custom evaluation questions for Tarangini Softworks HR Assistant."""

import pytest

from assistant.qa import answer


EVALUATION_CASES = [
    (
        "What are the standard working hours and core hours?",
        ["Monday to Friday", "42 hours", "10:00", "16:00"],
        ["2.1"],
    ),
    (
        "How many casual leave days does a permanent employee get?",
        ["7 days", "2 days"],
        ["4.1"],
    ),
    (
        "How many earned leave days are provided annually?",
        ["21 days", "1.75"],
        ["4.2"],
    ),
    (
        "How many sick leave days are available annually?",
        ["12 days"],
        ["4.3"],
    ),
    (
        "What is the night shift allowance?",
        ["400", "22:00", "06:00"],
        ["2.5"],
    ),
    (
        "What is the monthly mobile phone allowance?",
        ["600"],
        ["7.4"],
    ),
    (
        "How much home internet allowance can an eligible employee receive?",
        ["1000"],
        ["5.3"],
    ),
    (
        "What is the employee referral bonus?",
        ["30000", "3 months"],
        ["13.3"],
    ),
    (
        "Can I carry forward 25 days of earned leave to the next year?",
        ["20 days", "5 days"],
        ["4.2"],
    ),
    (
        "Can an employee take earned leave during probation?",
        ["No", "medical emergency"],
        ["4.2"],
    ),
    (
        "What happens if I take sick leave for three consecutive days?",
        ["medical certificate", "registered doctor"],
        ["4.3"],
    ),
    (
        "Can casual leave be combined with earned leave?",
        ["cannot", "not allowed", "No"],
        ["3.3"],
    ),
    (
        "Can I work from home on Wednesday?",
        ["No", "anchor day", "office"],
        ["5.1"],
    ),
    (
        "Can I work from another Indian city for 20 working days?",
        ["15 working days", "exception", "head of HR"],
        ["5.4", "25.1"],
    ),
    (
        "What happens if a manager does not respond to a leave request?",
        ["5 working days", "approved"],
        ["3.2"],
    ),
    (
        "Can I take earned leave during my notice period?",
        ["No", "sick leave", "medical certificate"],
        ["4.9"],
    ),
    (
        "I am a G2 employee travelling domestically for three nights. "
        "What is my daily allowance total?",
        ["2700"],
        ["6.2"],
    ),
    (
        "I am a G1 employee travelling to Mumbai. "
        "What is my maximum hotel allowance per night?",
        ["4200"],
        ["6.2"],
    ),
    (
        "My laptop was damaged through carelessness and repairs cost "
        "20000 rupees. How much must I pay?",
        ["10000", "50%"],
        ["9.3"],
    ),
    (
        "I have 40 days of leave without pay. Who must approve it?",
        ["30 days", "head of HR"],
        ["4.8"],
    ),
    (
        "I am a confirmed G2 employee. What is my notice period?",
        ["45 days"],
        ["8.1"],
    ),
    (
        "My resignation is received by HR on 10 March. "
        "When does my notice period start?",
        ["11 March"],
        ["8.1"],
    ),
    (
        "I work at a client site in another city for three months. "
        "What monthly deputation allowance do I receive?",
        ["8000", "24000"],
        ["21.1"],
    ),
    (
        "I arrive late beyond the grace period on five days in March. "
        "What is deducted?",
        ["half a day", "casual leave"],
        ["2.3"],
    ),
    (
        "I joined on 1 July. How many earned leave days do I receive "
        "for that first year?",
        ["10 days"],
        ["3.1"],
    ),
    (
        "Can I work from home for eight weeks because of a family emergency?",
        ["8 weeks", "manager", "HR"],
        ["5.2"],
    ),
    (
        "I have 18 unused earned leave days when leaving the company. "
        "How many can be paid out?",
        ["15 days", "basic salary"],
        ["4.2", "8.3"],
    ),
    (
        "An employee receives a gift card worth 500 rupees from a client. "
        "Can they accept it?",
        ["No", "gift cards", "never"],
        ["12.1"],
    ),
    (
        "According to the old 2023 policy, how many work-from-home days "
        "were allowed, and what is the current rule?",
        ["2 days", "3 days", "Wednesday"],
        ["5.1"],
    ),
    (
        "What is the company's annual bonus percentage for every employee?",
        ["does not specify", "not specified", "offer letter"],
        [],
    ),
]


def normalize(text):
    return " ".join(str(text).lower().split())


@pytest.mark.parametrize(
    "question, expected_terms, expected_sections",
    EVALUATION_CASES,
)
def test_custom_handbook_evaluation(
    question,
    expected_terms,
    expected_sections,
):
    result = answer(question)

    # Support both dictionary and string return formats.
    if isinstance(result, dict):
        response = result.get("answer", "")
        sections = result.get("sections", [])
        sections_text = " ".join(str(s) for s in sections)
    else:
        response = str(result)
        sections_text = response

    response_text = normalize(response)
    complete_text = normalize(response + " " + sections_text)

    assert response.strip(), f"Empty answer for: {question}"

    for term in expected_terms:
        assert normalize(term) in complete_text, (
            f"Missing expected information {term!r} "
            f"for question: {question}\n"
            f"Actual response: {response}"
        )

    for section in expected_sections:
        assert section.lower() in complete_text, (
            f"Missing section citation {section} "
            f"for question: {question}\n"
            f"Actual response: {response}"
        )
