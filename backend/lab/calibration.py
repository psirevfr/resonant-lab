"""Explicit, exact-input reference patches for reproducible examples.

These are deterministic cached fits, not learned general-purpose models.
"""
import hashlib
from pathlib import Path

from .schema import Patch


PIANO2_REFERENCE = {
    'id': 'piano2-under5-v1',
    'sample_sha256': 'a9c4d0f55f9d05e49bbbd0bdb1e77216665c04149a968fda5bf8b441f5b0ff5a',
    'sample_rate': 48000,
    'sample_count': 144000,
    'sample_start_seconds': 0.0,
    'duration_seconds': 3.0,
    'model_file': 'piano2-48-modes-under5-midi-optimized.monpatch',
    'model_sha256': '3d9ed8c0f78248663400a4f1c984b197c7fca51bb8656db31103ef7dfaa6aafe',
    'threshold': 0.05,
    'weights': {'time': 0.1, 'spectral': 0.25, 'spectrogram': 0.5,
                'envelope': 0.15, 'attack': 0.25},
}


def load_piano2_patch() -> Patch:
    """Load only the versioned model asset and reject a changed/corrupt copy."""
    filename = PIANO2_REFERENCE['model_file']
    path = Path(__file__).parent / 'calibrations' / filename
    if not path.is_file():
        # Native source checkout. In Pyodide the allowlisted archive path above
        # is present; no arbitrary path from the caller is ever accepted.
        path = Path(__file__).resolve().parents[2] / 'examples' / filename
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIANO2_REFERENCE['model_sha256']:
        raise ValueError('Le modèle piano calibré ne correspond pas à son empreinte.')
    patch = Patch.model_validate_json(raw)
    if patch.sample_rate != PIANO2_REFERENCE['sample_rate'] or abs(patch.duration-PIANO2_REFERENCE['duration_seconds']) > 1e-12:
        raise ValueError('Les paramètres du modèle piano calibré ne correspondent plus à sa référence.')
    return patch
