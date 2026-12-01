"""Deepgram Aura text-to-speech provider."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from agent.tts_provider import TTSProvider

from .config import get_env, positive_timeout, provider_config
from .http import error_detail, post

DEFAULT_MODEL = "aura-2-thalia-en"
DEFAULT_BASE_URL = "https://api.deepgram.com/v1"
# Flux voices live on the newer surface: /v2/speak with model=flux-{voice}-{lang}.
FLUX_BASE_URL = "https://api.deepgram.com/v2"


def _load_plugin_tts_config() -> dict[str, Any]:
    """The ``tts`` section the host is actually using.

    Do NOT go through ``provider_config("tts")``: that reads the raw profile file, which lags
    behind the host's in-process (merged) config, and the voice/expressivity set at runtime never
    showed up here — a ``flux-`` voice then reached /v1/speak and the whole reply failed with
    HTTP 400 "Flux models are not supported on the /v1/speak endpoint".
    """
    try:
        from hermes_cli.config import load_config
        cfg = load_config().get("tts")
        if isinstance(cfg, dict):
            return cfg
    except Exception:  # host config unavailable: fall back to the plugin's own reader
        pass
    return provider_config("tts")

_VOICES = [
    ("aura-2-thalia-en", "Thalia — clear, confident, energetic", "en", "female"),
    ("aura-2-asteria-en", "Asteria — warm, expressive", "en", "female"),
    ("aura-2-luna-en", "Luna — friendly, natural", "en", "female"),
    ("aura-2-orion-en", "Orion — approachable, professional", "en", "male"),
    ("aura-2-arcas-en", "Arcas — deep, calm", "en", "male"),
    ("aura-2-zeus-en", "Zeus — authoritative, steady", "en", "male"),
]

_FORMAT_PARAMS: dict[str, dict[str, str]] = {
    "mp3": {"encoding": "mp3"},
    "ogg": {"encoding": "opus", "container": "ogg"},
    "opus": {"encoding": "opus", "container": "ogg"},
    "wav": {"encoding": "linear16", "container": "wav"},
    "flac": {"encoding": "flac"},
}

# Flux (/v2/speak) only takes raw or G.711 in streaming; on the batch REST transport it
# accepts the containerised formats, so the same table applies minus the container juggling.
_FLUX_FORMAT_PARAMS: dict[str, dict[str, str]] = {
    "mp3": {"encoding": "mp3"},
    "ogg": {"encoding": "opus", "container": "ogg"},
    "opus": {"encoding": "opus", "container": "ogg"},
    "wav": {"encoding": "linear16", "container": "wav"},
}

_FLUX_SPANISH = [
    ("flux-aina-es", "Aina — femenina", "es", "female"),
    ("flux-carmen-es", "Carmen — femenina", "es", "female"),
    ("flux-cecilia-es", "Cecilia — femenina", "es", "female"),
    ("flux-fernanda-es", "Fernanda — femenina", "es", "female"),
    ("flux-fiorella-es", "Fiorella — femenina", "es", "female"),
    ("flux-patricia-es", "Patricia — femenina", "es", "female"),
    ("flux-pilar-es", "Pilar — femenina", "es", "female"),
    ("flux-valentina-es", "Valentina — femenina", "es", "female"),
    ("flux-ysabel-es", "Ysabel — femenina", "es", "female"),
    ("flux-alfredo-es", "Alfredo — masculina", "es", "male"),
    ("flux-duvan-es", "Duvan — masculina", "es", "male"),
    ("flux-eduardo-es", "Eduardo — masculina", "es", "male"),
    ("flux-ernesto-es", "Ernesto — masculina", "es", "male"),
    ("flux-gustavo-es", "Gustavo — masculina", "es", "male"),
    ("flux-jaime-es", "Jaime — masculina", "es", "male"),
    ("flux-martin-es", "Martin — masculina", "es", "male"),
    ("flux-mauricio-es", "Mauricio — masculina", "es", "male"),
    ("flux-rafael-es", "Rafael — masculina", "es", "male"),
    ("flux-tomas-es", "Tomas — masculina", "es", "male"),
]

_FLUX_ENGLISH = [
    ("flux-hannah-en", "Hannah — American, young", "en", "female"),
    ("flux-kit-en", "Kit — British, energetic", "en", "male"),
    ("flux-alexis-en", "Alexis — American, calm", "en", "female"),
    ("flux-cliff-en", "Cliff — American, deep", "en", "male"),
    ("flux-sienna-en", "Sienna — American, warm", "en", "female"),
    ("flux-cole-en", "Cole — American, engaging", "en", "male"),
    ("flux-brooke-en", "Brooke — American, fast", "en", "female"),
    ("flux-colin-en", "Colin — British, trustworthy", "en", "male"),
    ("flux-gemma-en", "Gemma — British, kind", "en", "female"),
    ("flux-haley-en", "Haley — American, empathetic", "en", "female"),
    ("flux-heather-en", "Heather — American, energetic", "en", "female"),
    ("flux-miles-en", "Miles — American, sincere", "en", "male"),
    ("flux-sean-en", "Sean — British, calming", "en", "male"),
]


class DeepgramTTSProvider(TTSProvider):
    """Deepgram Aura REST provider; no Deepgram SDK is required."""

    @property
    def name(self) -> str:
        return "deepgram"

    @property
    def display_name(self) -> str:
        return "Deepgram Aura"

    @property
    def voice_compatible(self) -> bool:
        return True

    def is_available(self) -> bool:
        return bool(get_env("DEEPGRAM_API_KEY"))

    def list_voices(self) -> list[dict[str, Any]]:
        return [
            {"id": voice_id, "display": display, "language": language, "gender": gender}
            for voice_id, display, language, gender in _VOICES
            + _FLUX_SPANISH
            + _FLUX_ENGLISH
        ]

    def list_models(self) -> list[dict[str, Any]]:
        return [
            {"id": voice_id, "display": display, "max_text_length": 4000}
            for voice_id, display, _language, _gender in _VOICES + _FLUX_SPANISH + _FLUX_ENGLISH
        ]

    def default_model(self) -> str:
        return DEFAULT_MODEL

    def default_voice(self) -> str:
        return DEFAULT_MODEL

    def get_setup_schema(self) -> dict[str, Any]:
        return {
            "name": "Deepgram Aura",
            "badge": "paid",
            "tag": "Low-latency Aura 2 speech synthesis",
            "env_vars": [
                {
                    "key": "DEEPGRAM_API_KEY",
                    "prompt": "Deepgram API key",
                    "url": "https://console.deepgram.com/",
                }
            ],
        }

    def synthesize(
        self,
        text: str,
        output_path: str,
        *,
        voice: str | None = None,
        model: str | None = None,
        speed: float | None = None,
        format: str = "mp3",
        **extra: Any,
    ) -> str:
        api_key = get_env("DEEPGRAM_API_KEY")
        if not api_key:
            raise ValueError("DEEPGRAM_API_KEY not set. Get one at https://console.deepgram.com/")
        if not text.strip():
            raise ValueError("Deepgram TTS text must not be empty")

        config = _load_plugin_tts_config()
        # The host hands over the resolved voice via `voice=` (tts.deepgram.voice). The old
        # `config.get("voice")` read a raw file that never carried the provider sub-key, so a
        # configured flux-* voice was silently replaced by the Aura default.
        voice_model = str(
            voice or model
            or (config.get("deepgram") or {}).get("voice")
            or config.get("voice") or config.get("model") or DEFAULT_MODEL
        ).strip()
        raw_provider_cfg = config.get("deepgram")
        provider_cfg: dict[str, Any] = raw_provider_cfg if isinstance(raw_provider_cfg, dict) else {}
        is_flux = voice_model.startswith("flux-")
        base_url = str(
            provider_cfg.get("base_url") or config.get("base_url") or get_env("DEEPGRAM_TTS_BASE_URL")
            or (FLUX_BASE_URL if is_flux else DEFAULT_BASE_URL)
        ).rstrip("/")
        if is_flux and "/v1" in base_url:
            base_url = base_url.replace("/v1", "/v2")  # a configured v1 URL must not host flux
        timeout = positive_timeout(provider_cfg.get("timeout", config.get("timeout", 60)), 60)

        requested_format = str(format or Path(output_path).suffix.lstrip(".") or "mp3").lower()
        table = _FLUX_FORMAT_PARAMS if is_flux else _FORMAT_PARAMS
        params: dict[str, Any] = {"model": voice_model}
        params.update(table.get(requested_format, table["mp3"]))
        for key in ("encoding", "container", "sample_rate", "bit_rate"):
            if config.get(key) not in (None, ""):
                params[key] = config[key]
        resolved_speed = speed if speed is not None else config.get("speed")
        if resolved_speed not in (None, ""):
            params["speed"] = resolved_speed
        # Flux exposes a delivery-register dial Aura has no equivalent for.
        expressivity = provider_cfg.get("expressivity", config.get("expressivity"))
        if is_flux and expressivity not in (None, ""):
            params["expressivity"] = expressivity

        response = post(
            url=f"{base_url}/speak",
            api_key=api_key,
            timeout=timeout,
            headers={"Content-Type": "application/json"},
            params=params,
            json={"text": text},
        )
        if response.status_code != 200:
            raise RuntimeError(
                f"Deepgram TTS API error (HTTP {response.status_code}): {error_detail(response)}"
            )
        if not response.content:
            raise RuntimeError("Deepgram TTS returned an empty audio response")

        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(response.content)
        return str(target)
