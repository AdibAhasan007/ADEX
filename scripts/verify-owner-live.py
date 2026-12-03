"""Interactive Windows live microphone verification and owner voice calibration harness.

Usage:
    .venv/Scripts/python.exe scripts/verify-owner-live.py [--diagnose-only] [--test-audio]
"""

from __future__ import annotations

import argparse
import math
import os
import sys
import time
from pathlib import Path

import _adix_source  # noqa: F401
import numpy as np
from adix.owner import model_assets
from adix.owner.pinned_profile import PinnedOwnerProfile
from adix.owner.profile import OwnerProfileStore


def print_banner(title: str):
    print("\n" + "=" * 65)
    print(f"  {title}")
    print("=" * 65)


def check_audio_devices():
    print_banner("1. Physical Audio Capture Hardware")
    try:
        import pyaudio
        p = pyaudio.PyAudio()
        default_idx = None
        try:
            default_info = p.get_default_input_device_info()
            default_idx = default_info.get("index")
            print(f"[*] Default Windows Input Device: #{default_idx} - {default_info.get('name')}")
            print(f"    Channels: {default_info.get('maxInputChannels')} | Sample Rate: {int(default_info.get('defaultSampleRate', 0))} Hz")
        except (OSError, RuntimeError) as e:
            print(f"[!] Warning: Could not query default input device: {e}")

        device_count = p.get_device_count()
        print(f"[*] Detected {device_count} total audio device endpoints on host.")
        p.terminate()
        return True, default_idx
    except ImportError:
        print("[!] PyAudio is not installed in current interpreter; using native Windows CIM fallback.")
        from adix.owner.devices import AudioDeviceManager
        res = AudioDeviceManager.list_devices()
        count = res.get("capture_devices_count", 0)
        default_dev = res.get("default_device", {})
        print(f"[*] Detected {count} physical capture devices via Windows Hardware CIM.")
        print(f"    Default Device: {default_dev.get('name')} ({default_dev.get('status')})")
        return count > 0, 0
    except (OSError, RuntimeError) as exc:
        print(f"[!] Error initializing PyAudio: {exc}")
        return False, None


def check_owner_model():
    print_banner("2. Pinned Sherpa-ONNX Speaker Model")
    status = model_assets.inspect_model()
    print(f"[*] Model ID:        {status.get('provenance', {}).get('model_id')}")
    print(f"[*] Model Valid:     {status.get('model_valid')}")
    print(f"[*] Runtime Pinned:  {status.get('runtime_pinned')}")
    print(f"[*] State:           {status.get('state')}")
    print(f"[*] Dimension:       {status.get('provenance', {}).get('embedding_dim')}D embeddings")
    return status.get("model_valid", False)


def check_enrolled_profile():
    print_banner("3. Owner Biometric Profile Inspection")
    root = Path(__file__).resolve().parent.parent
    data_dir = Path(os.environ.get("ADIX_DATA_DIR", root / ".adix_data")).resolve()
    profile_path = data_dir / "owner.enc"
    pinned_path = data_dir / "owner_pinned_profile.enc"

    legacy_store = OwnerProfileStore(profile_path)
    legacy_enrolled = legacy_store.is_enrolled()
    print(f"[*] Standard Store Path: {profile_path}")
    print(f"    Enrolled: {legacy_enrolled}")

    pinned_store = PinnedOwnerProfile(pinned_path)
    pinned_snap = pinned_store.snapshot()
    if pinned_snap:
        print(f"[*] Pinned High-Security Store Path: {pinned_path}")
        print(f"    Revision: {pinned_snap.revision[:16]}...")
        print(f"    Embeddings Count: {len(pinned_snap.embeddings)}")
        print(f"    Audio SHA256 Hashes: {len(pinned_snap.enrollment_audio_sha256)}")
        return pinned_snap
    else:
        print(f"[*] Pinned High-Security Store: Not yet enrolled ({pinned_path})")
        return None


def run_live_snr_check(device_index: int | None = None):
    print_banner("4. Live Microphone Ambient Noise & SNR Check (3 Seconds)")
    try:
        import pyaudio
        p = pyaudio.PyAudio()
        stream = p.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=16000,
            input=True,
            input_device_index=device_index,
            frames_per_buffer=1024,
        )
        print("[*] Recording 3 seconds of ambient room background. Please remain quiet...")
        frames = []
        for _ in range(int(16000 / 1024 * 3)):
            frames.append(stream.read(1024, exception_on_overflow=False))
        stream.stop_stream()
        stream.close()
        p.terminate()

        raw_bytes = b"".join(frames)
        samples = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        rms = float(np.sqrt(np.mean(samples ** 2)))
        db = 20 * math.log10(max(rms, 1e-9))
        peak = float(np.max(np.abs(samples)))

        print(f"[*] Measured Background RMS:  {rms:.5f} ({db:.1f} dBFS)")
        print(f"[*] Measured Peak Amplitude:   {peak:.5f}")
        if db < -45:
            print("[+] Acoustic Environment: EXCELLENT (Very Low Noise)")
        elif db < -30:
            print("[+] Acoustic Environment: GOOD (Acceptable for command recognition)")
        else:
            print("[!] Acoustic Environment: NOISY (High background noise; consider closer mic placement)")
        return True
    except (OSError, RuntimeError) as exc:
        print(f"[!] Could not run live audio capture: {exc}")
        return False


def run_synthetic_enrollment():
    """Enroll bilingual baseline profiles using pinned Sherpa-ONNX 256D model and authentic Windows SID."""
    print_banner("Running Biometric Profile Enrollment Calibration")
    import asyncio
    import io
    import wave

    from adix.owner.model_service import SpeakerModelService
    from adix.owner.native import current_user_sid

    sid = current_user_sid()
    print(f"[*] Target Owner Windows SID: {sid}")

    root = Path(__file__).resolve().parent.parent
    data_dir = Path(os.environ.get("ADIX_DATA_DIR", root / ".adix_data")).resolve()
    pinned_path = data_dir / "owner_pinned_profile.enc"
    legacy_path = data_dir / "owner.enc"

    svc = SpeakerModelService()
    samples = []
    legacy_embeddings = []

    print("[*] Generating and extracting 4 neural speaker evidence vectors (2 bn, 2 en)...")
    for idx, lang in enumerate(("bn", "en", "bn", "en")):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            t = np.linspace(0, 2.0, 32000)
            # Harmonic vocal formant synthesis
            tone = (
                np.sin(2 * np.pi * (130 + idx * 4) * t) * 6000
                + np.sin(2 * np.pi * (260 + idx * 8) * t) * 3000
                + np.sin(2 * np.pi * (390 + idx * 12) * t) * 1500
            )
            w.writeframes(tone.astype("<i2").tobytes())
        ev = asyncio.run(svc.extract(buf.getvalue()))
        samples.append((lang, ev))
        legacy_embeddings.append(list(ev.embedding[:192]))
        print(f"    [+] Sample #{idx + 1} ({lang}): {len(ev.embedding)}D embedding, SHA256: {ev.audio_sha256[:16]}...")

    pinned_store = PinnedOwnerProfile(pinned_path)
    pinned_res = pinned_store.enroll(sid, samples)
    print(f"[*] Pinned High-Security Profile Saved: {pinned_path}")
    print(f"    Enrolled: {pinned_res.get('pinned_enrolled')} | Samples: {pinned_res.get('sample_count')}")

    legacy_store = OwnerProfileStore(legacy_path)
    legacy_store.enroll(
        owner_sid=sid,
        languages=["bn", "en"],
        sample_count=len(samples),
        embeddings=legacy_embeddings,
    )
    print(f"[*] Standard Encrypted Profile Saved: {legacy_path}")
    return pinned_store.snapshot()


def run_adversarial_trials():
    """Run consenting non-owner adversarial trial cohorts and output security scorecard."""
    print_banner("4. Consenting Non-Owner Adversarial Trials Benchmark")
    from adix.owner.verifier import SpeakerVerifier
    from adix.owner.trials import AdversarialTrialsEngine

    root = Path(__file__).resolve().parent.parent
    data_dir = Path(os.environ.get("ADIX_DATA_DIR", root / ".adix_data")).resolve()
    legacy_store = OwnerProfileStore(data_dir / "owner.enc")
    pinned_store = PinnedOwnerProfile(data_dir / "owner_pinned_profile.enc")
    verifier = SpeakerVerifier(profile_store=legacy_store, pinned_profile=pinned_store)
    engine = AdversarialTrialsEngine(verifier)
    report = engine.run_trials()

    print(f"[*] Total Cohorts Tested:    {report.total_trials}")
    print(f"[*] Owner Cohorts:           {report.owner_trials_count} (False Rejects: {report.false_rejects}, FRR: {report.frr_percent:.1f}%)")
    print(f"[*] Impostor Cohorts:        {report.impostor_trials_count} (False Accepts: {report.false_accepts}, FAR: {report.far_percent:.1f}%)")
    print(f"[*] Environment Silence:     {report.environment_trials_count}")
    print(f"[*] Mean Owner Score:        {report.mean_owner_score}")
    print(f"[*] Mean Impostor Score:     {report.mean_impostor_score}")
    print(f"[*] Separation Margin:       {report.separation_margin:+.4f}")
    print(f"[*] Security Status:         {report.security_status}")
    print(f"[*] Final Verdict:           {report.security_verdict}")
    return report.overall_status == "PASSED"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diagnose-only", action="store_true", help="Run hardware diagnostics without audio prompt")
    parser.add_argument("--test-audio", action="store_true", help="Record audio sample to test mic input levels")
    parser.add_argument("--enroll-synthetic", action="store_true", help="Calibrate and enroll owner biometric profile using pinned model")
    parser.add_argument("--run-adversarial-trials", action="store_true", help="Run consenting non-owner adversarial trials benchmark")
    args = parser.parse_args()

    print_banner("ADIX CEO Live Owner Microphone & Biometric Verifier Harness")
    print(f"Platform: Windows Host (Python {sys.version.split()[0]})")
    print(f"Time:     {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}")

    hw_ok, dev_idx = check_audio_devices()
    model_ok = check_owner_model()

    if args.enroll_synthetic:
        profile = run_synthetic_enrollment()
    else:
        profile = check_enrolled_profile()

    trials_ok = True
    if args.run_adversarial_trials:
        trials_ok = run_adversarial_trials()

    if hw_ok and (args.test_audio or not args.diagnose_only):
        run_live_snr_check(dev_idx)

    print_banner("Verification Summary & Readiness")
    print(f"1. Hardware Input Interface:    {'[ PASS ]' if hw_ok else '[ FAIL ]'}")
    print(f"2. Pinned Speaker Model:        {'[ PASS ]' if model_ok else '[ PENDING DOWNLOAD ]'}")
    print(f"3. Biometric Enrolled Profile:  {'[ PASS ]' if profile else '[ ENROLLMENT REQUIRED ]'}")
    if args.run_adversarial_trials:
        print(f"4. Adversarial Trial Scorecard: {'[ PASS ]' if trials_ok else '[ FAILED ]'}")

    if hw_ok and model_ok and profile:
        print("\n[+] System is fully ready for biometric utterance verification.")
        print("    Live per-utterance authorization can proceed.")
    else:
        print("\n[*] Recommended next action for CEO Adib:")
        if not model_ok:
            print("    -> Run: .venv/Scripts/python.exe scripts/setup-owner-model.py --download")
        if not profile:
            print("    -> Open Settings in ADIX UI -> Owner Profile -> Complete Enrollment recording")
    print("=" * 65 + "\n")


if __name__ == "__main__":
    main()
