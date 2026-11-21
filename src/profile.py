"""Risk questionnaire -> recommended profile, and the alert when the client picks a riskier one.

Two scores, each between 0 and 1:
- capacity: can the client afford losses? (horizon, share of savings, income stability)
- tolerance: is the client willing to bear losses? (reaction to a 20% fall, largest
  acceptable loss, goal)

Each score gives a profile (below 1/3: Conservative, below 2/3: Balanced, else Dynamic), and
the recommended profile is the MORE PRUDENT of the two: a client who is willing to take risk
but cannot afford losses stays prudent, and the reverse.

The questions and their points are a first draft, to be validated by the group: they are all in
QUESTIONS, so they can be changed without touching the rest. No Streamlit import here.
"""

PROFILES = ["Conservative", "Balanced", "Dynamic"]   # from the most prudent to the most aggressive

# question id -> text, part ("capacity" or "tolerance") and answer -> points
QUESTIONS = {
    "horizon": {
        "text": "When will you need this money?",
        "part": "capacity",
        "options": {"In less than 3 years": 0, "In 3 to 7 years": 1, "In more than 7 years": 2},
    },
    "savings": {
        "text": "What share of your savings would this portfolio represent?",
        "part": "capacity",
        "options": {"More than 75%": 0, "25% to 75%": 1, "Less than 25%": 2},
    },
    "income": {
        "text": "How stable are your income and job?",
        "part": "capacity",
        "options": {"Unstable or uncertain": 0, "Fairly stable": 1, "Very stable": 2},
    },
    "drop": {
        "text": "Your portfolio loses 20% in one year. What do you do?",
        "part": "tolerance",
        "options": {"I sell everything": 0, "I sell part of it": 1, "I wait for it to recover": 2, "I buy more": 3},
    },
    "max_loss": {
        "text": "What is the largest loss over one year you could accept?",
        "part": "tolerance",
        "options": {"Less than 5%": 0, "5% to 15%": 1, "15% to 25%": 2, "More than 25%": 3},
    },
    "goal": {
        "text": "What is your main goal?",
        "part": "tolerance",
        "options": {"Protect my capital": 0, "Grow my capital steadily": 1, "Maximise long-term growth": 2},
    },
}

# Answer to the "horizon" question -> horizon used by the analyses (probability of loss)
HORIZONS = {"In less than 3 years": "Short", "In 3 to 7 years": "Medium", "In more than 7 years": "Long"}


def score(answers, part):
    """Score between 0 and 1 for one part: points obtained / maximum points of that part."""
    ids = [q for q, spec in QUESTIONS.items() if spec["part"] == part]
    points = sum(QUESTIONS[q]["options"][answers[q]] for q in ids)
    best = sum(max(QUESTIONS[q]["options"].values()) for q in ids)
    return points / best


def profile_from_score(s):
    """0 to 1/3: Conservative, 1/3 to 2/3: Balanced, 2/3 to 1: Dynamic."""
    if s < 1 / 3:
        return "Conservative"
    if s < 2 / 3:
        return "Balanced"
    return "Dynamic"


def recommended_profile(answers):
    """Recommended profile = the more prudent of the capacity and tolerance profiles.

    Returns (recommended, capacity profile, tolerance profile).
    """
    by_capacity = profile_from_score(score(answers, "capacity"))
    by_tolerance = profile_from_score(score(answers, "tolerance"))
    recommended = min(by_capacity, by_tolerance, key=PROFILES.index)
    return recommended, by_capacity, by_tolerance


def is_more_aggressive(chosen, recommended):
    """Alert 1: True if the profile chosen by the client is riskier than the recommended one."""
    return PROFILES.index(chosen) > PROFILES.index(recommended)
