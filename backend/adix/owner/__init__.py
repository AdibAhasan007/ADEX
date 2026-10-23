"""Windows owner-setup foundation; this package does not unlock voice commands."""

try:
    from .capture import CaptureController, EnergyVAD
    from .devices import AudioDeviceManager
    from .trials import AdversarialTrialsEngine, AdversarialTrialsReport
    from .verifier import (
        AudioQualityGate,
        SpeakerEmbeddingExtractor,
        SpeakerVerifier,
        VerificationResult,
    )
except ImportError:
    # Isolated base Python -S workers do not load site-packages (numpy, torch).
    pass

__all__ = [
    "AdversarialTrialsEngine",
    "AdversarialTrialsReport",
    "AudioDeviceManager",
    "AudioQualityGate",
    "CaptureController",
    "EnergyVAD",
    "SpeakerEmbeddingExtractor",
    "SpeakerVerifier",
    "VerificationResult",
]


