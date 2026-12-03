from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .config import Config

logger = logging.getLogger(__name__)


def _decode_audio_pyav(audio_path: str, sampling_rate: int = 16000):
    """Decodifica cualquier formato de audio a un array float32 mono a 16 kHz usando PyAV.
    Evita el argumento incompatible 'metadata_errors' en versiones recientes de PyAV.
    """
    import av
    import numpy as np

    resampler = av.audio.resampler.AudioResampler(
        format="s16",
        layout="mono",
        rate=sampling_rate,
    )
    chunks: list[np.ndarray] = []

    with av.open(audio_path, mode="r") as container:
        for frame in container.decode(audio=0):
            for resampled in resampler.resample(frame):
                chunks.append(resampled.to_ndarray().reshape(-1))
        for resampled in resampler.resample(None):
            chunks.append(resampled.to_ndarray().reshape(-1))

    if not chunks:
        return np.array([], dtype=np.float32)

    audio_s16 = np.concatenate(chunks)
    return audio_s16.astype(np.float32) / 32768.0


class SpeechToText:
    """Transcripción de audio a texto usando faster-whisper con carga perezosa."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._model = None

    def _get_device_and_compute_type(self) -> tuple[str, str]:
        device = self.cfg.whisper_device
        if device == "auto":
            try:
                import torch
                device = "cuda" if torch.cuda.is_available() else "cpu"
            except Exception:
                device = "cpu"

        compute_type = self.cfg.whisper_compute_type
        if compute_type == "default":
            compute_type = "float16" if device == "cuda" else "int8"

        return device, compute_type

    def _load_model(self):
        if self._model is not None:
            return self._model

        from faster_whisper import WhisperModel

        device, compute_type = self._get_device_and_compute_type()
        logger.info("Cargando faster-whisper '%s' en %s (%s)...", self.cfg.whisper_model, device, compute_type)
        self._model = WhisperModel(self.cfg.whisper_model, device=device, compute_type=compute_type)
        return self._model

    def transcribe(self, audio_path: str) -> str:
        """Transcribe un archivo de audio y devuelve el texto plano.
        Si la ruta está vacía o es None, devuelve cadena vacía.
        """
        if not audio_path or not str(audio_path).strip():
            return ""

        model = self._load_model()
        audio_input = _decode_audio_pyav(str(audio_path), sampling_rate=16000)
        if len(audio_input) == 0:
            return ""

        segments, _ = model.transcribe(
            audio_input,
            language=self.cfg.language,
            beam_size=5,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        texts = [seg.text.strip() for seg in segments if seg.text.strip()]
        return " ".join(texts)
