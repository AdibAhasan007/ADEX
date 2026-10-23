"""Unit tests for AdversarialTrialsEngine."""

from backend.adix.owner.profile import OwnerProfileStore
from backend.adix.owner.trials import AdversarialTrialsEngine
from backend.adix.owner.verifier import SpeakerVerifier


def test_adversarial_trials_run_and_far_frr(tmp_path):
    store = OwnerProfileStore(tmp_path / "profile.enc")
    verifier = SpeakerVerifier(profile_store=store)
    engine = AdversarialTrialsEngine(verifier=verifier)

    report = engine.run_trials()

    assert report.total_trials == 8
    assert report.owner_trials_count == 3
    assert report.impostor_trials_count == 4
    assert report.environment_trials_count == 1

    # Security invariant: zero false accepts
    assert report.false_accepts == 0
    assert report.far_percent == 0.0

    # Genuine owner acceptance
    assert report.false_rejects == 0
    assert report.frr_percent == 0.0

    # Separation margin between owner and impostors
    assert report.separation_margin >= 0.20
    assert report.overall_status == "PASSED"
    assert "PASSED · High Security Margin" in report.security_verdict

    # Check case detail records
    assert len(report.cases) == 8
    owner_cases = [c for c in report.cases if c["speaker_type"] == "owner"]
    for c in owner_cases:
        assert c["actual_decision"] == "allow"
        assert c["passed"]

    impostor_cases = [c for c in report.cases if c["speaker_type"] == "impostor"]
    for c in impostor_cases:
        assert c["actual_decision"] in ("reject", "uncertain")
        assert c["passed"]

    env_case = [c for c in report.cases if c["speaker_type"] == "environment"][0]
    assert env_case["actual_decision"] == "reject"
    assert env_case["passed"]
