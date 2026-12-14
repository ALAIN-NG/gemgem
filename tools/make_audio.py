"""Synthétise tous les sons et la musique du jeu (libres de droits) :
    python tools/make_audio.py
Produit des fichiers .ogg (format lu par Pygame sur ordinateur et dans le navigateur).
"""
import os
import subprocess
import tempfile
import wave

import numpy as np
from scipy.signal import butter, lfilter

SR = 44100
ROOT = os.path.join(os.path.dirname(__file__), "..", "assets")
rng = np.random.default_rng(42)


def t(dur):
    return np.arange(int(SR * dur)) / SR


def env(n, attack=0.005, decay=0.2, sustain=0.0, release=0.05, dur=None):
    """Enveloppe ADSR simple (n échantillons)."""
    a = int(SR * attack)
    r = int(SR * release)
    e = np.ones(n) * sustain
    e[:a] = np.linspace(0, 1, a, endpoint=False) if a else e[:a]
    d = min(int(SR * decay), max(0, n - a))
    e[a:a + d] = sustain + (1 - sustain) * np.exp(-5 * np.linspace(0, 1, d))
    if r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def bell(freq, dur, bright=1.0):
    x = t(dur)
    s = (np.sin(2 * np.pi * freq * x)
         + 0.45 * bright * np.sin(2 * np.pi * freq * 2.01 * x) * np.exp(-x * 9)
         + 0.25 * bright * np.sin(2 * np.pi * freq * 3.98 * x) * np.exp(-x * 14)
         + 0.10 * np.sin(2 * np.pi * freq * 0.5 * x))
    return s * np.exp(-x * 5.5) * env(len(x), 0.002, dur, 0, 0.03)


def noise(dur):
    return rng.uniform(-1, 1, int(SR * dur))


def lowpass(x, cutoff, order=2):
    b, a = butter(order, cutoff / (SR / 2), "low")
    return lfilter(b, a, x)


def highpass(x, cutoff, order=2):
    b, a = butter(order, cutoff / (SR / 2), "high")
    return lfilter(b, a, x)


def chirp(f0, f1, dur, shape="sin"):
    x = t(dur)
    f = np.geomspace(f0, f1, len(x))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) if shape == "sin" else np.sign(np.sin(ph)) * 0.5


def note(n):
    """Numéro MIDI -> fréquence."""
    return 440.0 * 2 ** ((n - 69) / 12)


def mix(*parts, length=None):
    n = length or max(len(p[1]) + int(p[0] * SR) for p in parts)
    out = np.zeros(n)
    for start, sig in parts:
        i = int(start * SR)
        seg = sig[: max(0, n - i)]
        out[i:i + len(seg)] += seg
    return out


def save(name, x, stereo=None, quality=4):
    x = x / max(1e-9, np.max(np.abs(x if stereo is None else np.concatenate([x, stereo])))) * 0.89
    if stereo is not None:
        stereo = stereo / max(1e-9, np.max(np.abs(stereo))) * 0.89
        data = np.stack([x, stereo], axis=1)
        ch = 2
    else:
        data = x[:, None]
        ch = 1
    pcm = (data * 32767).astype(np.int16)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        tmp = f.name
    with wave.open(tmp, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    out = os.path.join(ROOT, name)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-c:a", "libvorbis", "-q:a", str(quality), out], check=True)
    os.unlink(tmp)


# --------------------------------------------------------------------- effets
def make_sfx():
    d = "sounds/"
    # sélection : petit « bip » doux
    x = t(0.09)
    save(d + "select.ogg", np.sin(2 * np.pi * np.geomspace(900, 1300, len(x)) * x) * env(len(x), 0.003, 0.08) * 0.6)
    # échange : souffle filtré
    w = lowpass(noise(0.16), 2500) * np.hanning(int(SR * 0.16))
    save(d + "swap.ogg", w + 0.3 * chirp(300, 700, 0.16) * np.hanning(int(SR * 0.16)))
    # mauvais échange : deux notes graves descendantes
    save(d + "bad.ogg", mix((0, chirp(330, 220, 0.12, "sq") * env(int(SR * 0.12), 0.003, 0.12)),
                             (0.13, chirp(250, 160, 0.16, "sq") * env(int(SR * 0.16), 0.003, 0.16))))
    # alignements : gamme pentatonique montante (une note par vague de cascade)
    scale = [72, 74, 76, 79, 81, 84, 86, 88]
    for i, n in enumerate(scale):
        save(d + f"match{i}.ogg", mix((0, bell(note(n), 0.5)), (0.04, 0.5 * bell(note(n + 12), 0.35))))
    # bombe : boum grave
    x = t(0.7)
    boom = np.sin(2 * np.pi * np.cumsum(np.geomspace(140, 38, len(x))) / SR) * np.exp(-x * 5)
    crack = lowpass(noise(0.7), 1200) * np.exp(-x * 9)
    save(d + "bomb.ogg", boom + 0.8 * crack)
    # étoile : rayon laser
    x = t(0.45)
    zap = chirp(300, 2400, 0.45) * np.exp(-x * 4) + 0.3 * highpass(noise(0.45), 3000) * np.exp(-x * 10)
    save(d + "star.ogg", zap)
    # cube : pluie de clochettes
    parts = [(k * 0.045, 0.6 * bell(note(84 + [0, 4, 7, 12, 16, 19, 24, 28][k % 8]), 0.5)) for k in range(14)]
    save(d + "cube.ogg", mix(*parts))
    # création d'un pouvoir : carillon brillant
    save(d + "create.ogg", mix((0, bell(note(88), 0.6)), (0.07, bell(note(95), 0.6)), (0.14, 0.7 * bell(note(100), 0.7))))
    # mélange : tourbillon
    x = t(0.8)
    swirl = lowpass(noise(0.8), 3000) * np.sin(np.pi * x / 0.8) + 0.4 * chirp(200, 900, 0.8) * np.sin(np.pi * x / 0.8)
    save(d + "shuffle.ogg", swirl)
    # niveau gagné : petite fanfare
    save(d + "level.ogg", mix(*[(i * 0.11, bell(note(n), 0.8, 1.3)) for i, n in enumerate([72, 76, 79, 84])],
                               (0.44, 0.8 * bell(note(88), 1.0, 1.3))))
    # fin de partie : trois notes descendantes
    save(d + "gameover.ogg", mix(*[(i * 0.22, bell(note(n), 0.9, 0.6)) for i, n in enumerate([72, 67, 63])]))
    # étoile gagnée
    save(d + "starwin.ogg", mix((0, bell(note(96), 0.5, 1.5)), (0.06, bell(note(103), 0.5, 1.5))))
    # tic-tac des dernières secondes
    x = t(0.05)
    save(d + "tick.ogg", highpass(noise(0.05), 2000) * np.exp(-x * 80) + 0.4 * np.sin(2 * np.pi * 1800 * x) * np.exp(-x * 60))
    # glace qui se brise
    x = t(0.25)
    save(d + "ice.ogg", highpass(noise(0.25), 2500) * np.exp(-x * 18) + 0.4 * bell(note(98), 0.25))
    # combo (voix synthétique simple : accord brillant)
    save(d + "combo.ogg", mix(*[(0, 0.7 * bell(note(n), 0.9, 1.2)) for n in (79, 83, 86, 91)]))


# --------------------------------------------------------------------- musique
def pad(freqs, dur):
    x = t(dur)
    s = np.zeros(len(x))
    for f in freqs:
        for det in (-0.12, 0.0, 0.12):  # léger désaccord = son chaleureux
            s += np.sin(2 * np.pi * f * (1 + det / 100) * x + rng.uniform(0, 6))
            s += 0.3 * np.sin(2 * np.pi * 2 * f * (1 + det / 100) * x)
    e = np.minimum(1, np.minimum(x / 0.6, (dur - x) / 0.6))
    return s * e / len(freqs)


def pluck(freq, dur):
    x = t(dur)
    s = np.sin(2 * np.pi * freq * x) + 0.5 * np.sin(2 * np.pi * freq * 2 * x) * np.exp(-x * 10)
    return s * np.exp(-x * 7) * env(len(x), 0.002, dur, 0, 0.02)


def kick(dur=0.35):
    x = t(dur)
    return np.sin(2 * np.pi * np.cumsum(np.geomspace(110, 42, len(x))) / SR) * np.exp(-x * 11)


def hat(dur=0.06):
    x = t(dur)
    return highpass(noise(dur), 7000) * np.exp(-x * 60)


def make_music(name, bpm, chords, arp_pattern, bars_per_chord=2, loops=2, drums=True, seed=0):
    beat = 60 / bpm
    bar = 4 * beat
    total = len(chords) * bars_per_chord * bar * loops
    n = int(total * SR)
    left, right = np.zeros(n), np.zeros(n)

    def add(buf, start, sig, gain):
        i = int(start * SR)
        seg = sig[: max(0, n - i)]
        buf[i:i + len(seg)] += seg * gain

    pos = 0.0
    for loop in range(loops):
        for ci, chord in enumerate(chords):
            dur = bars_per_chord * bar
            p = pad([note(m) for m in chord], dur + 0.6)
            p = lowpass(p, 1400)
            add(left, pos, p, 0.20)
            add(right, pos, p, 0.20)
            # basse
            for b in range(bars_per_chord * 2):
                bs = pluck(note(chord[0] - 12), beat * 2)
                add(left, pos + b * 2 * beat, lowpass(bs, 600), 0.35)
                add(right, pos + b * 2 * beat, lowpass(bs, 600), 0.35)
            # arpège (alternance gauche/droite)
            steps = int(bars_per_chord * 8)
            for s in range(steps):
                idx = arp_pattern[s % len(arp_pattern)]
                if idx is None:
                    continue
                m = chord[idx % len(chord)] + 12 * (idx // len(chord)) + 12
                pl = pluck(note(m), beat * 0.9)
                g = 0.16 if loop == 0 and ci == 0 and s < 4 else 0.20
                add(left if s % 2 == 0 else right, pos + s * beat / 2, pl, g)
                add(right if s % 2 == 0 else left, pos + s * beat / 2 + 0.012, pl, g * 0.45)
            if drums and not (loop == 0 and ci == 0):
                for b in range(bars_per_chord * 4):
                    if b % 2 == 0:
                        add(left, pos + b * beat, kick(), 0.30)
                        add(right, pos + b * beat, kick(), 0.30)
                    hh = hat()
                    add(left, pos + b * beat + beat / 2, hh, 0.06)
                    add(right, pos + b * beat + beat / 2, hh, 0.08)
            pos += dur
    # fondu de bouclage très court pour éviter les clics
    fade = int(0.02 * SR)
    for buf in (left, right):
        buf[:fade] *= np.linspace(0, 1, fade)
        buf[-fade:] *= np.linspace(1, 0, fade)
    save(f"music/{name}.ogg", left, right, quality=3)


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "sounds"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "music"), exist_ok=True)
    make_sfx()
    # Menu : calme. Jeu : un peu plus entraînant.
    make_music("menu", 84, [[57, 60, 64, 67], [53, 57, 60, 64], [48, 52, 55, 59], [55, 59, 62, 65]],
               [0, 2, 1, 3, 4, 2, 1, None], drums=False)
    make_music("jeu", 104, [[60, 64, 67, 71], [57, 60, 64, 67], [53, 57, 60, 64], [55, 59, 62, 65]],
               [0, 1, 2, 4, 3, 2, 1, 2])
    print("sons et musiques générés")
