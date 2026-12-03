"""Runtime personas with deterministic intents and proven selected-voice activation.

Persona preferences grant no tool or speaker authority. Saved user settings are
preserved; each service session starts with ADEX selected and voice unverified.
"""

import asyncio
from collections import OrderedDict
from pathlib import Path
import re
import time
import unicodedata
import uuid

from .speech.router import SpeechRouterError

PERSONAS = {"adex": ("ADEX", "male"), "mimi": ("MIMI", "female")}
_ADEX = r"(?:adex|adix|এডেক্স|এডিক্স|অ্যাডেক্স)"
_MIMI = r"(?:mimi|mime|মিমি|মিমী)"


def persona_intent(text):
    """Recognize a whole explicit switch command, never a name mentioned in prose."""
    if not isinstance(text, str) or not 1 <= len(text) <= 500:
        return None
    if any(c in text for c in '\"\'“”‘’«»`'):
        return None
    normalized = unicodedata.normalize("NFC", text).casefold().strip()
    normalized = re.sub(r"[,：:]", " ", normalized)
    normalized = " ".join(normalized.split()).rstrip(" .!।")
    for target, other, name in (("mimi", _ADEX, _MIMI), ("adex", _MIMI, _ADEX)):
        prefix = rf"(?:{other}\s+)?"
        if re.fullmatch(prefix + rf"(?:switch to|call|bring|change to|talk to|speak to|connect to)\s+{name}", normalized):
            return target
        if re.fullmatch(prefix + rf"(?:where is|who is|kothay|koi)\s+{name}\??", normalized):
            return target
        if re.fullmatch(prefix + rf"(?:switch to|change to)\s+{name}\s+(?:voice|persona)", normalized):
            return target
        if re.fullmatch(prefix + rf"(?:switch persona to|change persona to)\s+{name}", normalized):
            return target
        if re.fullmatch(prefix + rf"{name}\s+(?:ke dako|কে ডাকো|কে ডাক|ডাকো|ডাক)", normalized):
            return target
        if re.fullmatch(prefix + rf"(?:{name}\s+(?:koi|কই|কোথায়|কোথায়|kothay|where)|মিমিকে ডাকো|মিমিকে ডাক)\??", normalized):
            return target

        if re.fullmatch(prefix + rf"{name}\s*(?:এর সাথে কথা বলতে চাই|র সাথে কথা বলতে চাই|এর সাথে কথা বলব|র সাথে কথা বলব|এর সাথে কথা বলি|র সাথে কথা বলি)", normalized):
            return target
        if re.fullmatch(prefix + rf"{name}\s*(?:er sathe kotha bolte chai|er sathe kotha bolbo|er shathe kotha bolte chai|er shathe kotha bolbo)", normalized):
            return target
        if re.fullmatch(prefix + rf"{name}\s*(?:ke niye asho|কে নিয়ে এসো|কে নিয়ে এসো|কে আনো|কে নিয়ে আসো|কে নিয়ে আস|কে নিয়ে আস)", normalized):
            return target
    aliases = {
        "switch to female": "mimi", "female voice": "mimi", "switch to female voice": "mimi",
        "নারী কণ্ঠ": "mimi", "মেয়ে কণ্ঠ": "mimi", "মেয়েদের কণ্ঠ": "mimi",
        "switch to male": "adex", "male voice": "adex", "switch to male voice": "adex",
        "পুরুষ কণ্ঠ": "adex", "ছেলে কণ্ঠ": "adex",
        "mimi": "mimi", "mime": "mimi", "মিমি": "mimi", "মিমী": "mimi",
        "where is mimi": "mimi", "who is mimi": "mimi",
        "mimi kothay": "mimi", "mime kothay": "mimi", "mimi koi": "mimi",
        "মিমি কোথায়": "mimi", "মিমি কই": "mimi", "মিমি কোথায়": "mimi",
        "adex": "adex", "adix": "adex", "এডেক্স": "adex", "এডিক্স": "adex",
        "where is adex": "adex", "where is adix": "adex",
        "adex kothay": "adex", "adix kothay": "adex", "adex koi": "adex",
        "এডেক্স কোথায়": "adex", "এডেক্স কই": "adex", "এডেক্স কোথায়": "adex",
    }
    return aliases.get(normalized)



class PersonaSwitchError(RuntimeError):
    """A requested persona was not activated; the previously active persona remains."""


def _request_id(value):
    try:
        if not isinstance(value, str) or str(uuid.UUID(value)) != value:
            raise ValueError
    except (ValueError, AttributeError) as exc:
        raise PersonaSwitchError("A unique canonical UUID request_id is required.") from exc
    return value


class PersonaCoordinator:
    def __init__(self, speech, output_dir: Path):
        self.speech, self.output_dir = speech, Path(output_dir)
        self.active = "adex"
        self.state = "unverified"
        self.message = "ADEX selected. Its configured voice has not been activated in this session."
        self.timeout_s = 150
        self._activated = False
        self._activated_selection = None
        self._operation = None
        self._request_id = None
        self._generation = 0
        self._closed = False
        self._attempts = OrderedDict()

    @property
    def gender(self):
        return PERSONAS[self.active][1]

    @property
    def running(self):
        return self._operation is not None and not self._operation.done()

    def status(self):
        name, gender = PERSONAS[self.active]
        voices = {}
        try:
            voices = {language: self.speech.select(language, gender).voice_id for language in ("en", "bn")}
        except SpeechRouterError:
            pass
        state, message = self.state, self.message
        if state == "ready" and self._activated_selection is not None:
            try:
                if self.speech.select(self._activated_selection.language, gender) != self._activated_selection:
                    state, message = "unverified", "Voice settings changed. Activate the selected persona again."
            except SpeechRouterError:
                state, message = "unavailable", "Configure the selected speech provider in AI Engine & Providers."
        engine = None if self._activated_selection is None else {
            key: getattr(self._activated_selection, key) for key in ("provider_id", "model_id", "voice_id", "language")
        }
        return {"active": self.active, "name": name, "gender": gender,
                "voice": voices, "engine": engine, "state": state, "message": message}

    def _remember(self, request_id):
        now = time.monotonic()
        while self._attempts and next(iter(self._attempts.values())) <= now:
            self._attempts.popitem(last=False)
        if request_id in self._attempts:
            raise PersonaSwitchError("Persona attempt was already used or cancelled. Try a new attempt.")
        if len(self._attempts) >= 256:
            raise PersonaSwitchError("Too many persona attempts. Wait before trying again.")
        self._attempts[request_id] = now + 600

    async def switch(self, target, language, request_id, *, can_commit=None):
        request_id = _request_id(request_id)
        if target not in PERSONAS or language not in ("bn", "en"):
            raise PersonaSwitchError("Choose ADEX or MIMI and Bengali or English.")
        if self._closed or self.running:
            raise PersonaSwitchError("Persona activation is closed or already running.")
        self._remember(request_id)
        self._generation += 1
        generation = self._generation
        self.state, self.message = "switching", f"Activating {PERSONAS[target][0]}'s configured voice…"
        operation = self._operation = asyncio.create_task(self._switch(target, language, generation, can_commit))
        self._request_id = request_id
        try:
            return await asyncio.shield(operation)
        except asyncio.CancelledError:
            if operation.done() and not operation.cancelled():
                return operation.result()
            await self.cancel(request_id)
            raise
        finally:
            if self._operation is operation and operation.done():
                self._operation, self._request_id = None, None

    async def _switch(self, target, language, generation, can_commit):
        name, gender = PERSONAS[target]
        text = f"হ্যাঁ আদিব, আমি {name}। বলুন, কীভাবে সাহায্য করব?" if language == "bn" else f"Yes Adib, {name} is here. How can I help?"
        output = self.output_dir / f"{uuid.uuid4()}.wav"
        published = False
        try:
            async with asyncio.timeout(self.timeout_s):
                selection = self.speech.select(language, gender)
                evidence = await self.speech.synthesize(text, selection, output, deadline=time.monotonic() + self.timeout_s)
                self.speech.validate_evidence(evidence, text, selection, output)
                if self._closed or generation != self._generation or (can_commit is not None and not can_commit()):
                    raise PersonaSwitchError("Persona activation was cancelled or authorization changed.")
                # No await between the final stable-context check and publication.
                self.active, self._activated = target, True
                self._activated_selection = selection
                self.state, self.message = "ready", f"{name}'s configured {language.upper()} voice activated."
                published = True
                return {"persona": self.status(), "audio_path": output, "response_text": text}
        except asyncio.CancelledError:
            self.state = "ready" if self._activated else "unverified"
            self.message = "Persona activation cancelled. The previous persona remains selected."
            raise
        except Exception as exc:
            self.state = "unavailable"
            code = f" ({exc.code})" if isinstance(exc, SpeechRouterError) else ""
            self.message = f"Requested voice could not activate{code}. The previous persona remains selected. Check Voice setup."
            raise PersonaSwitchError(self.message) from exc
        finally:
            if not published:
                output.unlink(missing_ok=True)

    async def cancel(self, request_id=None):
        if request_id is not None:
            request_id = _request_id(request_id)
            if request_id not in self._attempts:
                self._remember(request_id)
            if request_id != self._request_id:
                return False
        operation = self._operation
        if operation is None or operation.done():
            return False
        self._generation += 1
        if not operation.cancelling():
            operation.cancel()
        interrupted = False
        while not operation.done():
            try:
                await asyncio.shield(operation)
            except asyncio.CancelledError:
                interrupted |= not operation.done()
            except Exception:
                if not operation.done():
                    raise
        if interrupted:
            raise asyncio.CancelledError
        return True

    async def close(self):
        self._closed = True
        await self.cancel()
