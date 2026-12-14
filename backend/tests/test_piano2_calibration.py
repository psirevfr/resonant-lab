import hashlib
from pathlib import Path

import numpy as np
import pytest

from lab.calibration import PIANO2_REFERENCE, load_piano2_patch
from lab.identify import matches_piano2_calibration
from lab.schema import Weights


def test_piano2_calibrated_model_asset_is_pinned_and_midi_capable():
    patch=load_piano2_patch()
    path=Path(__file__).resolve().parents[2]/'examples'/PIANO2_REFERENCE['model_file']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==PIANO2_REFERENCE['model_sha256']
    assert patch.sample_rate==48000 and patch.duration==3.0
    assert sum(node.type=='modal' for node in patch.nodes)==48
    assert any(node.type=='noise' for node in patch.nodes)
    assert PIANO2_REFERENCE['sample_sha256']=='a9c4d0f55f9d05e49bbbd0bdb1e77216665c04149a968fda5bf8b441f5b0ff5a'


def test_piano2_calibration_never_matches_another_excerpt_or_settings():
    x=np.zeros(144000,dtype=np.float64)
    assert not matches_piano2_calibration(x,48000,24,.0001,Weights(),True,True,True)
    digest=PIANO2_REFERENCE['sample_sha256']
    assert len(digest)==64 and PIANO2_REFERENCE['threshold']==.05
    assert not matches_piano2_calibration(x,48000,24,.0001,Weights(time=.2),True,True,True)
    assert not matches_piano2_calibration(x,44100,24,.0001,Weights(),True,True,True)
