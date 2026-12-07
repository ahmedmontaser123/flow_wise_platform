import re
import sys
from typing import Any

import spacy


# ============================================================
# 2. SPACY CLEANER
# ============================================================

class SpacyCleaner:
    """
    Tokenization and lemmatization.

    Falls back to a blank English tokenizer if the model
    is unavailable.
    """

    def __init__(self, model_name: str = "en_core_web_sm") -> None:
        try:
            self.nlp = spacy.load(
                model_name,
                disable=["ner", "parser"],
            )
            self.use_lemmas = "lemmatizer" in self.nlp.pipe_names

        except (OSError, ImportError):
            self.nlp = spacy.blank("en")
            self.use_lemmas = False

            print(
                "[warn] en_core_web_sm unavailable; "
                "using tokenizer only. Install with: "
                "python -m spacy download en_core_web_sm",
                file=sys.stderr,
            )

    @staticmethod
    def _protect_terms(text: str) -> str:
        terms = {
            r"(?i)\bC\+\+": "TECHCPP",
            r"(?i)\bC#\b": "TECHCSHARP",
            r"(?i)\.NET\b": "TECHDOTNET",
            r"(?i)\bNode\.js\b": "TECHNODEJS",
            r"(?i)\bASP\.NET\b": "TECHASPNET",
        }

        for pattern, replacement in terms.items():
            text = re.sub(pattern, replacement, text)

        return text

    def clean(self, value: Any) -> str:
        if value is None:
            return ""

        text = self._protect_terms(str(value).strip())

        if not text:
            return ""

        replacements = {
            "techcpp": "c++",
            "techcsharp": "c#",
            "techdotnet": ".net",
            "technodejs": "node.js",
            "techaspnet": "asp.net",
        }

        output = []

        for token in self.nlp(text):
            if token.is_space or token.is_punct:
                continue

            word = token.text.lower().strip()

            if not word:
                continue

            if word in replacements:
                word = replacements[word]

            elif self.use_lemmas and token.pos_ in {
                "NOUN",
                "VERB",
                "ADJ",
                "ADV",
            }:
                lemma = token.lemma_.strip().lower()

                if lemma and lemma != "-pron-":
                    word = lemma

            output.append(word)

        return " ".join(output)


_CLEANER = SpacyCleaner()
