"""Only the question goes to the classifier. The answer is the reference label."""

import dspy


def _example(question: str, answer: str) -> dspy.Example:
    # Only question is passed to Predict. The metric reads the expected answer.
    return dspy.Example(question=question, answer=answer).with_inputs("question")


# MIPROv2 studies these examples to propose new instructions.
TRAIN = [
    _example("When does the library open?", "opening_hours"),
    _example("Are you closed on Sundays?", "opening_hours"),
    _example("How much does membership cost?", "membership"),
    _example("How do I get a library card?", "membership"),
    _example("Can I borrow three books?", "book_loans"),
    _example("How do I renew a novel?", "book_loans"),
    _example("What is the weather today?", "unknown"),
    _example("Can I print a document here?", "unknown"),
]

# MIPROv2 compares candidate instructions on these questions.
VALIDATION = [
    _example("What time do you close on Friday?", "opening_hours"),
    _example("How do I become a member?", "membership"),
    _example("When is my book due?", "book_loans"),
    _example("Do you offer free Wi-Fi?", "unknown"),
]

# Only the before-and-after evaluation sees these questions.
TEST = [
    _example("Can I visit on Saturday morning?", "opening_hours"),
    _example("Is the library open after 6 pm?", "opening_hours"),
    _example("Is there an annual fee to join?", "membership"),
    _example("Can children sign up for a card?", "membership"),
    _example("How many novels can I check out?", "book_loans"),
    _example("Can I keep a borrowed book for another week?", "book_loans"),
    _example("Where can I park my bicycle?", "unknown"),
    _example("Who won the football match?", "unknown"),
]
