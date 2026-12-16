# Voice ID: how Vision knows it's you

```mermaid
flowchart LR
    A[Utterance] --> B{≥ 0.8 s?}
    B -- no --> X[reject]
    B -- yes --> C[Speaker encoder]
    C --> D[Score against every enrolled profile]
    D --> E{best ≥ its own threshold?}
    E -- no --> X
    E -- yes --> F{best is the owner?}
    F -- no --> Y[recognised, not obeyed]
    F -- yes --> G[transcribe + act]
    G --> H{score ≥ threshold + margin?}
    H -- yes --> I[add to profile · adaptive]
```

## Encoders

| Encoder | Install | Notes |
|---|---|---|
| **ECAPA-TDNN** (SpeechBrain, trained on VoxCeleb) | `pip install "open-vision-ai[voice-pro]"` | State of the art. Cosine similarity on 192-d embeddings. Recommended. |
| **MFCC statistics** | built in (NumPy only) | Mean and spread of 19 MFCCs + deltas, scored with a per-speaker normalised distance that weights each feature by how stable it is *for your voice*. Works with no extra downloads; less robust to noise and very similar voices. |

`voice.encoder = "auto"` uses ECAPA when available.

## Calibrated thresholds

A fixed threshold is wrong for most people: some voices are more consistent than others. Each
profile keeps every enrollment embedding and computes **leave-one-out** scores (each sample
against the rest). The threshold is `mean − 3·std` of those scores, clipped to a safe range,
so it adapts to how consistent you are. You can override it with `voice.threshold_override`.

## Multiple people

Enroll family members with `vision voice enroll --name Ana`. An utterance is attributed to the
best-scoring profile, so someone who sounds a bit like you is recognised as *themselves* and is
not obeyed as the owner.

## Getting better over time

With `voice.adaptive_update = true`, utterances that pass the threshold by a clear margin are
added to your profile (rolling window of 60, the first 10 enrollment samples are always kept),
so Vision adapts to your voice across the day, microphones and colds.

## Tips

* Enroll with the microphone you'll use, in a quiet room, at your normal volume.
* Read the six phrases naturally; more samples (`--samples 10`) improve accuracy.
* `vision voice test` shows the score and threshold so you can see the margin.

## Limits

Speaker verification is a convenience lock, not a password. A good recording of your voice
can fool it. Vision therefore still asks for confirmation before installs, running code or any
dangerous action, whoever is speaking.
