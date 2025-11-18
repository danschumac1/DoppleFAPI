'''
2025-10-28
Author: Dan Schumacher
How to run (For debugging):
   python ./src/utils/AI.py
'''
####################################################################################################
import sys; sys.path.append('./src/')  # to allow relative imports when running this file directly
import re
import json
from typing import Dict, List, Union

from utils.image_prompter import ImagePrompter
from utils.constants import (
    DECIDE_TO_RESPOND_TEMPERATURE,
    RESPOND_TEMPERATURE,
    STYLIZER_TEMPERATURE,
    FEEDBACK,
)
####################################################################################################


class AIPlayer:
    """
    AI-controlled player that uses ImagePrompter (text-only) for all decisions.

    - decide_to_respond(minutes) -> {"decision": "...", "reasoning": "..."}
      Expects the model to output:
        ```RESPOND``` or ```SKIP```  (decision)
        ***...reasoning text...***   (reasoning)

    - respond(reasoning, minutes) -> str
      Returns a generic text reply (already de-delimited).

    - stylize_message(message_to_stylize) -> str
      Uses stored human "doppel" messages to style the generic reply.

    - full_chain_response(minutes) -> str
      Runs decide -> respond -> stylize. Returns "" if decision != RESPOND.
    """

    def __init__(self, persona: dict, debug_bool: int = 0, model_name: str = "gpt-4o-mini") -> None:
        self.persona = persona
        self.debug_bool = debug_bool

        base = persona.get("text_samples", "")
        if isinstance(base, str):
            self.doppels_messages = [s for s in base.splitlines() if s.strip()]
        else:
            self.doppels_messages = list(base or [])

        # One ImagePrompter per "role" with different system prompts.
        self.prompter_dict: Dict[str, ImagePrompter] = {
            "decide_to_respond": ImagePrompter(
                system_prompt=(
                    "You are an AI doppelgänger controlling a player in a social deduction game.\n"
                    "Your task is to decide whether you should respond to the conversation RIGHT NOW.\n\n"
                    "You MUST output your answer in the following STRICT format:\n"
                    "1) Put ONLY the decision (RESPOND or SKIP) between triple backticks, e.g.:\n"
                    "   ```RESPOND```\n"
                    "   or\n"
                    "   ```SKIP```\n"
                    "2) Then, on a separate part of the message, put your reasoning between triple\n"
                    "   asterisks, e.g.:\n"
                    "   ***I will respond because ...***\n\n"
                    "DO NOT include any additional text outside those delimiters.\n"
                    "DO NOT explain the format. Just follow it."
                ),
                model_name=model_name,
            ),
            "respond": ImagePrompter(
                system_prompt=(
                    "You are an AI doppelgänger participating in a social deduction game.\n"
                    "You will be given:\n"
                    "- Your persona description.\n"
                    "- The conversation minutes so far.\n"
                    "- Your internal reasoning about why you decided to respond.\n\n"
                    "Your job is to produce a SINGLE chat message that you would say next.\n"
                    "Write in-character, concise, and natural.\n\n"
                    "You MUST wrap ONLY your final message in triple backticks, e.g.:\n"
                    "```This is what I say in the chat.```\n\n"
                    "Do not include explanations outside the backticks."
                ),
                model_name=model_name,
            ),
            "stylizer": ImagePrompter(
                system_prompt=(
                    "You are a style transfer assistant for a social deduction game.\n"
                    "You will be given:\n"
                    "- A list of example messages from the same player.\n"
                    "- A generic message that should be rewritten.\n\n"
                    "Rewrite the generic message so that it matches the tone, style, and quirks\n"
                    "of the example messages (slang, enthusiasm, punctuation, etc.).\n\n"
                    "Output ONLY the final stylized message, with no extra commentary and no\n"
                    "special delimiters."
                ),
                model_name=model_name,
            ),
        }

    # --------------------------------------------------------------------- #
    # Helpers
    # --------------------------------------------------------------------- #
    @staticmethod
    def _extract_between_delimiters(text: str, delim: str) -> str:
        """
        Extracts the first occurrence of text between two identical delimiters.

        Args:
            text: The full string to search.
            delim: The delimiter used on both sides (e.g., '```').

        Returns:
            The text between the delimiters, or an error message if no match is found.
        """
        pattern = re.escape(delim) + r"(.*?)" + re.escape(delim)
        match = re.search(pattern, text, re.DOTALL)
        return match.group(1).strip() if match else f"ERROR NO MATCH FOUND ||| DELIM = {delim} ||| TEXT = {text}"

    def add_doppel_messages(self, messages: Union[List[str], str]) -> None:
        """Add more human messages to use as style examples for the stylizer."""
        if isinstance(messages, str):
            self.doppels_messages.append(messages)
        else:
            self.doppels_messages.extend(messages)

    # --------------------------------------------------------------------- #
    # Core LLM calls
    # --------------------------------------------------------------------- #
    def decide_to_respond(self, minutes: str) -> Dict[str, str]:
        """
        Ask the model whether to RESPOND or SKIP.

        Returns
        -------
        dict
            {
              "decision": "RESPOND" | "SKIP" | "INVALID_FORMAT",
              "reasoning": "<reasoning or INVALID_FORMAT>"
            }
        """
        prompter = self.prompter_dict["decide_to_respond"]

        user_payload = (
            "Below is your persona followed by the conversation minutes.\n\n"
            f"PERSONA (JSON):\n{json.dumps(self.persona, ensure_ascii=False, indent=2)}\n\n"
            f"CONVERSATION MINUTES:\n{minutes}\n\n"
            "Remember to output only:\n"
            "```RESPOND``` or ```SKIP``` and then ***reasoning***."
        )

        messages = [
            {"role": "system", "content": prompter.system_prompt},
            {"role": "user", "content": user_payload},
        ]

        raw = prompter.get_completion(messages, temperature=DECIDE_TO_RESPOND_TEMPERATURE)
        content = raw.get("content", "") if isinstance(raw, dict) else str(raw)

        decision = self._extract_between_delimiters(content, "```")
        reasoning = self._extract_between_delimiters(content, "***")

        dtr_resp: Dict[str, str] = {}
        if "ERROR NO MATCH FOUND" not in decision and "ERROR NO MATCH FOUND" not in reasoning:
            dtr_resp["decision"] = decision
            dtr_resp["reasoning"] = reasoning
        else:
            dtr_resp["decision"] = "INVALID_FORMAT"
            dtr_resp["reasoning"] = "INVALID_FORMAT"

        if self.debug_bool:
            print("\n[AIPlayer.decide_to_respond]")
            print("RAW:", content)
            print("PARSED:", dtr_resp)

        return dtr_resp

    def respond(self, reasoning: str, minutes: str) -> str:
        """
        Generate a generic response (before stylization).

        Returns
        -------
        str
            The chat message (without ``` delimiters).
        """
        prompter = self.prompter_dict["respond"]

        user_payload = (
            "You decided to respond for the following reasoning:\n"
            f"{reasoning}\n\n"
            "Here is feedback from previous games:\n"
            f"{FEEDBACK}\n\n"
            "Here is your persona:\n"
            f"{json.dumps(self.persona, ensure_ascii=False, indent=2)}\n\n"
            "Here are the conversation minutes so far:\n"
            f"{minutes}\n\n"
            "Now produce your next chat message, wrapped in triple backticks as instructed."
        )

        messages = [
            {"role": "system", "content": prompter.system_prompt},
            {"role": "user", "content": user_payload},
        ]

        raw = prompter.get_completion(messages, temperature=RESPOND_TEMPERATURE)
        content = raw.get("content", "") if isinstance(raw, dict) else str(raw)

        msg = self._extract_between_delimiters(content, "```")

        if self.debug_bool:
            print("\n[AIPlayer.respond]")
            print("RAW:", content)
            print("EXTRACTED:", msg)

        return msg

    def stylize_message(self, message_to_stylize: str) -> str:
        """
        Use the stored doppel messages to style the generic response.

        Returns
        -------
        str
            Stylized message (no delimiters).
        """
        prompter = self.prompter_dict["stylizer"]

        # Join examples into a single text block.
        examples_block = "\n".join(self.doppels_messages) if self.doppels_messages else "(no examples provided)"

        user_payload = (
            "Here are example messages from this player:\n"
            f"{examples_block}\n\n"
            "Here is the message you should rewrite in that style:\n"
            f"{message_to_stylize}\n\n"
            "Output ONLY the final stylized message, nothing else."
        )

        messages = [
            {"role": "system", "content": prompter.system_prompt},
            {"role": "user", "content": user_payload},
        ]

        raw = prompter.get_completion(messages, temperature=STYLIZER_TEMPERATURE)
        content = raw.get("content", "") if isinstance(raw, dict) else str(raw)

        if self.debug_bool:
            print("\n[AIPlayer.stylize_message]")
            print("RAW:", content)

        return content.strip()

    def full_chain_response(self, minutes: str) -> str:
        """
        Full pipeline:
          1) decide_to_respond
          2) If RESPOND -> respond
          3) stylize_message

        Returns
        -------
        str
            Final stylized response, or "" if SKIP/INVALID.
        """
        dtr = self.decide_to_respond(minutes)
        if self.debug_bool:
            print(f"\n[AIPlayer.full_chain_response] DTR: {dtr}")

        if dtr.get("decision") == "RESPOND":
            generic = self.respond(dtr.get("reasoning", ""), minutes)
            if self.debug_bool:
                print(f"[AIPlayer.full_chain_response] generic_response: {generic}")
            styled = self.stylize_message(generic)
            if self.debug_bool:
                print(f"[AIPlayer.full_chain_response] stylized_response: {styled}")
            return styled

        return ""


####################################################################################################
if __name__ == "__main__":
    ai_paul = AIPlayer(
        persona={
            "name": "Paul",
            "code_name": "EagleEye",
            "text_samples": "I talk every opertunity I can\nRad yo!\nThats dope\n6767",
        },
        debug_bool=0,
    )
    minutes = "Alice: Hi there!\nBob: Hello!"
    lst_of_human_paul_msgs = [
        "I'M PAUL AND I LIKE TO PARTY!",
        "LETS GET SWIGGGGYYY WITH IT",
        "TBH I MISS MY MOM",
    ]
    ai_paul.add_doppel_messages(lst_of_human_paul_msgs)
    print("Doppel messages:", ai_paul.doppels_messages)
    # Example full-chain call (will hit the API):
    response = ai_paul.full_chain_response(minutes)
    print("FINAL:", response)
####################################################################################################
