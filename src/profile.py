"""Risk questionnaire -> recommended profile, and the alert when the client picks a riskier one.

Two scores, each between 0 and 1:
- capacity: can the client afford losses? (horizon, share of savings, income stability)
- tolerance: is the client willing to bear losses? (reaction to a 20% fall, largest
  acceptable loss, goal)

Each score gives a profile (below 1/3: Conservative, below 2/3: Balanced, else Dynamic), and
the recommended profile is the MORE PRUDENT of the two: a client who is willing to take risk
but cannot afford losses stays prudent, and the reverse.

Two answers are also caps, whatever the other points (CAPS): a short horizon caps the capacity
(no time to wait for a recovery), and the largest acceptable loss caps the tolerance. The loss
caps follow what each profile lost in 2008 (SAA, depending on the currency: -5 to -10%, -17 to
-22% and -30 to -35%): a client who accepts at most 15% stays Conservative.

The questions and their points are all in QUESTIONS, so they can be changed without touching the
rest. No Streamlit import here.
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

# Answers that cap the profile of their part, whatever the score: answer -> (most risky profile allowed, reason)
CAPS = {
    "horizon": {
        "In less than 3 years": ("Conservative", "you need the money in less than 3 years: no time to wait for a recovery"),
        "In 3 to 7 years": ("Balanced", "you need the money in 3 to 7 years"),
    },
    "max_loss": {
        "Less than 5%": ("Conservative", "you accept a loss of less than 5% in one year"),
        "5% to 15%": ("Conservative", "you accept a loss of at most 15% in one year (a Balanced portfolio lost 17 to 22% in 2008)"),
        "15% to 25%": ("Balanced", "you accept a loss of at most 25% in one year (a Dynamic portfolio lost 30 to 35% in 2008)"),
    },
}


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


def caps(answers, part):
    """The caps that bind on one part: [(profile allowed, reason)], from CAPS."""
    return [CAPS[q][answers[q]] for q in CAPS if QUESTIONS[q]["part"] == part and answers[q] in CAPS[q]]


def part_profile(answers, part):
    """Profile of one part: the one given by its score, lowered by its caps if needed."""
    return min([profile_from_score(score(answers, part))] + [cap for cap, _ in caps(answers, part)], key=PROFILES.index)


def recommended_profile(answers):
    """Recommended profile = the more prudent of the capacity and tolerance profiles (caps included).

    Returns (recommended, capacity profile, tolerance profile).
    """
    by_capacity = part_profile(answers, "capacity")
    by_tolerance = part_profile(answers, "tolerance")
    recommended = min(by_capacity, by_tolerance, key=PROFILES.index)
    return recommended, by_capacity, by_tolerance


def cap_reasons(answers):
    """Why the recommended profile is lower than the scores alone would give (empty if no cap binds)."""
    by_scores = min(profile_from_score(score(answers, "capacity")), profile_from_score(score(answers, "tolerance")), key=PROFILES.index)
    recommended = recommended_profile(answers)[0]
    if recommended == by_scores:
        return []
    return [reason for part in ("capacity", "tolerance") for cap, reason in caps(answers, part) if cap == recommended]


def is_more_aggressive(chosen, recommended):
    """Alert 1: True if the profile chosen by the client is riskier than the recommended one."""
    return PROFILES.index(chosen) > PROFILES.index(recommended)
