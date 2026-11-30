"""Translation helper wrapping deep_translator/MyMemoryTranslator."""

import re

from deep_translator import MyMemoryTranslator

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


class Translator:
    def __init__(self, target, email, skip=False, source="en-US"):
        self.skip = skip
        self._cache = {}
        self._client = (
            None
            if skip
            else MyMemoryTranslator(source=source, target=target, email=email)
        )

    @staticmethod
    def _chunk_text(text, max_len=480):
        text = text.strip()
        if len(text) <= max_len:
            return [text]

        chunks, current = [], ""
        for sentence in _SENTENCE_SPLIT_RE.split(text):
            if len(sentence) > max_len:
                if current:
                    chunks.append(current)
                    current = ""
                for word in sentence.split():
                    if len(word) > max_len:
                        if current:
                            chunks.append(current)
                            current = ""
                        for i in range(0, len(word), max_len):
                            chunks.append(word[i : i + max_len])
                    elif len(current) + len(word) + (1 if current else 0) <= max_len:
                        current = f"{current} {word}".strip()
                    else:
                        chunks.append(current)
                        current = word
            elif len(current) + len(sentence) + (1 if current else 0) <= max_len:
                current = f"{current} {sentence}".strip()
            else:
                if current:
                    chunks.append(current)
                current = sentence

        if current:
            chunks.append(current)
        return chunks

    def translate(self, text):
        if self.skip or not text or not text.strip():
            return text

        key = text.strip()
        if key in self._cache:
            return self._cache[key]

        try:
            translated_chunks = [
                self._client.translate(chunk)
                for chunk in self._chunk_text(key)
            ]
            result = " ".join(translated_chunks)
            self._cache[key] = result
            return result
        except Exception as exc:
            print(f"Translation failed: {exc}")
            return text

