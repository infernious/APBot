"""Counting-channel-only celebrations; callers must commit a successful count first."""
import random
import re
from utils.counting_numbers import bare

MILESTONES = {
    21: "what's 9 + 10?", 42: 'The answer to life, the universe, and everything.',
    67: '6️⃣7️⃣', 69: 'nice', 100: 'Triple digits! 🎉', 144: 'Fibonacci spotted 👀',
    256: "8 bits wasn't enough.", 314: "happy pi day (pretend it's march)",
    404: 'Number not found.', 420: '🤨', 512: 'Halfway to 1024!',
    1000: 'WE HIT 1000!! 🎉', 1024: 'CS students rn: 😍', 1234: '1, 2, 3, 4 🎵',
    1337: 'h4ck3r', 1600: 'Perfect SAT score.', 1729: 'Ramanujan would be proud.',
    2048: 'You win! Wait, wrong game.', 31337: '3l1t3 h4ck3r', 100000: 'please touch grass',
}
# Disjoint buckets: exact marginal probabilities, not cascading independent rolls.
ROLL_SIZE = 3750
ENCOUNTERS = (
    (3, '🏴‍☠️ Mythical Encounter', 0xED4245),
    (30, '👑 Legendary Encounter', 0xF1C40F),
    (50, '🔮 Epic Encounter', 0x9B59B6),
    (75, '💠 Rare Encounter', 0x3498DB),
    (150, '🍀 Uncommon Encounter', 0x57F287),
)


def contextual_count(text, number, expected):
    # Exactly this expression only. No false equations, other expressions, or /test overrides.
    if number == 19 and expected == 21 and re.fullmatch(r'9\s*\+\s*10', bare(text), re.ASCII):
        return 21
    return number


def milestone_reply(number, text):
    if number==21 and contextual_count(text,19,21)==21:
        return '21. 😭'
    return MILESTONES.get(number)


def encounter_for_roll(roll):
    if not 0 <= roll < ROLL_SIZE: raise ValueError('Invalid encounter roll')
    for weight,title,color in ENCOUNTERS:
        if roll<weight: return title,color
        roll-=weight
    return None


def roll_encounter():
    return encounter_for_roll(random.randrange(ROLL_SIZE))


def encounter_description(title, mention):
    if title == ENCOUNTERS[0][1]:
        return f"Congratulations, {mention}! You've discovered the **AP Students Pirate Token!**"
    return f'Congratulations, {mention}!'
