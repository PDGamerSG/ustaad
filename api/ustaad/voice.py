"""Speech in and speech out. Sarvam first, then Gnani for recognition.

Without keys the browser uses its own speech functions, so the API reports
`available` and leaves the choice to the client.
"""

import logging

import httpx

from ustaad.config import Settings

log = logging.getLogger(__name__)

SARVAM_URL = "https://api.sarvam.ai"
GNANI_URL = "https://api.vachana.ai"
TIMEOUT = 30.0
ERRORS = (httpx.HTTPError, ValueError, KeyError, IndexError)


class VoiceError(Exception):
    """Every configured provider failed."""


class Voice:
    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self._sarvam_key = settings.sarvam_api_key
        self._gnani_key = settings.gnani_api_key
        self._client = client or httpx.Client(timeout=TIMEOUT)

    @property
    def can_listen(self) -> bool:
        return bool(self._sarvam_key or self._gnani_key)

    @property
    def can_speak(self) -> bool:
        return bool(self._sarvam_key)

    def transcribe(self, audio: bytes, filename: str, mime: str, lang: str) -> tuple[str, str]:
        """Return the text and the provider that produced it."""
        providers = []
        if self._sarvam_key:
            providers.append(("sarvam", self._sarvam_listen))
        if self._gnani_key:
            providers.append(("gnani", self._gnani_listen))
        for name, listen in providers:
            try:
                text = listen(audio, filename, mime, lang).strip()
            except ERRORS as error:
                log.warning("%s could not transcribe: %s", name, type(error).__name__)
                continue
            if text:
                return text, name
        raise VoiceError("no provider could transcribe the audio")

    def _sarvam_listen(self, audio: bytes, filename: str, mime: str, lang: str) -> str:
        response = self._client.post(
            f"{SARVAM_URL}/speech-to-text",
            headers={"api-subscription-key": self._sarvam_key},
            files={"file": (filename, audio, mime)},
            # codemix keeps English workshop words in Latin letters.
            data={"model": "saaras:v4", "mode": "codemix", "language_code": f"{lang}-IN"},
        )
        response.raise_for_status()
        return response.json()["transcript"]

    def _gnani_listen(self, audio: bytes, filename: str, mime: str, lang: str) -> str:
        response = self._client.post(
            f"{GNANI_URL}/stt/v3",
            headers={"X-API-Key-ID": self._gnani_key},
            files={"audio_file": (filename, audio, mime)},
            data={"language_code": f"{lang}-IN"},
        )
        response.raise_for_status()
        return response.json()["transcript"]

    def speak(self, text: str, lang: str) -> str:
        """Return a base64 WAV file."""
        try:
            response = self._client.post(
                f"{SARVAM_URL}/text-to-speech",
                headers={"api-subscription-key": self._sarvam_key},
                json={"text": text, "language_code": f"{lang}-IN", "model": "bulbul:v3"},
            )
            response.raise_for_status()
            return response.json()["audios"][0]
        except ERRORS as error:
            log.warning("sarvam could not speak: %s", type(error).__name__)
            raise VoiceError("speech output failed") from error
