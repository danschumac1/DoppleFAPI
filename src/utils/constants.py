from typing import List


DB_PATH = "./data/chat.db"
PLAYERS_DB_PATH = "./data/players.db"
LOBBIES_DB_PATH = "./data/lobbies.db"

DECIDE_TO_RESPOND_TEMPERATURE=0.0
RESPOND_TEMPERATURE=0.7
STYLIZER_TEMPERATURE=0.7
FEEDBACK=(
    "Remember to stay in character and respond according to your persona.",
    "Avoid generic or out-of-character replies.",
    "Use the style and tone consistent with your persona.",
    "Incorporate specific details from your persona to enhance authenticity."
)
BASE_PROMPT_PATH = "./data/prompts/"
CODE_NAMES: List[str] = [
    "Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot",
    "Golf", "Hotel", "India", "Juliett", "Kilo", "Lima",
    "Mike", "November", "Oscar", "Papa", "Quebec", "Romeo",
    "Sierra", "Tango", "Uniform", "Victor", "Whiskey",
    "X-ray", "Yankee", "Zulu"
]
COLORS: List[str] = [
    "Red", "Blue", "Green", "Yellow", "Purple", "Orange",
]
