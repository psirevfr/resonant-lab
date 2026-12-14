from io import BytesIO

import numpy as np
import soundfile as sf

from lab.audio import read_wav


def wav(samples, sample_rate=16000):
    output=BytesIO()
    sf.write(output,samples,sample_rate,format='WAV',subtype='FLOAT')
    return output.getvalue()


def test_import_trims_leading_silence_at_minus_50_dbfs_and_preserves_original():
    sample_rate=16000
    source=np.r_[np.zeros(1600),np.full(3200,.004)].astype(np.float64)
    data=wav(source,sample_rate)

    recording=read_wav(data,'test.wav')

    assert recording.trimmed_start_seconds==.1
    assert len(recording.samples)==3200
    assert recording.original==data
    metadata=recording.metadata()
    assert metadata['duration']==.2
    assert metadata['original_duration']==.3
    assert metadata['trimmed_start_seconds']==.1


def test_import_keeps_audio_that_never_crosses_threshold():
    source=np.full(3200,.001,dtype=np.float64)
    data=wav(source)

    recording=read_wav(data,'quiet.wav')

    assert recording.trimmed_start_seconds==0
    assert len(recording.samples)==len(source)


def test_import_preserves_sub_millisecond_waveform_zero_crossing():
    sample_rate=44100
    t=np.arange(sample_rate,dtype=np.float64)/sample_rate
    source=np.sin(2*np.pi*440*t)
    data=wav(source,sample_rate)

    recording=read_wav(data,'sine.wav')

    assert recording.trimmed_start_seconds==0
    assert len(recording.samples)==len(source)


def test_import_preserves_quiet_attack_shorter_than_fifteen_ms():
    sample_rate=48000
    quiet=round(.010*sample_rate)
    source=np.r_[np.full(quiet,.001),np.full(sample_rate-quiet,.01)].astype(np.float64)
    data=wav(source,sample_rate)

    recording=read_wav(data,'quiet-attack.wav')

    assert recording.trimmed_start_seconds==0
    assert len(recording.samples)==len(source)
