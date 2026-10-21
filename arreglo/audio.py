"""Carga de audio vía ffmpeg (cualquier formato: wav, aiff, flac, mp3, m4a...)."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import numpy as np

SR = 44100


def _ffmpeg() -> str:
    env = os.environ.get("ARREGLO_FFMPEG")
    if env:
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise RuntimeError(
        "No encuentro ffmpeg. Instalalo (winget install ffmpeg) o definí ARREGLO_FFMPEG con la ruta al ejecutable."
    )


def _leer_wav(path: Path, sr: int) -> np.ndarray | None:
    """Lee un WAV estéreo a `sr` (PCM 16/24/32 o float) sin lanzar ffmpeg, con las mismas muestras que da ffmpeg.
    Devuelve None si hace falta convertir (otra frecuencia, mono, multicanal, compresión, archivo raro)."""
    import struct

    with open(path, "rb") as f:
        cab = f.read(12)
        if len(cab) < 12 or cab[:4] != b"RIFF" or cab[8:12] != b"WAVE":
            return None
        fmt = None
        while True:
            h = f.read(8)
            if len(h) < 8:
                return None
            cid, tam = h[:4], struct.unpack("<I", h[4:])[0]
            if cid == b"data":
                break
            d = f.read(tam + (tam & 1))
            if cid == b"fmt " and tam >= 16:
                tag, canales, frec, _, bloque, bits = struct.unpack("<HHIIHH", d[:16])
                if tag == 0xFFFE and tam >= 26:  # WAVE_FORMAT_EXTENSIBLE: el formato real va en el subformato
                    tag = struct.unpack("<H", d[24:26])[0]
                fmt = (tag, canales, frec, bloque, bits)
        inicio = f.tell()
    if fmt is None:
        return None
    tag, canales, frec, bloque, bits = fmt
    if canales != 2 or frec != sr or bloque != 2 * bits // 8 or not 0 < tam <= path.stat().st_size - inicio:
        return None
    n = tam // bloque * 2  # muestras (L y R intercaladas), sin un frame incompleto al final
    if tag == 1 and bits == 16:
        x = np.fromfile(path, "<i2", n, offset=inicio).astype(np.float32) * np.float32(1 / (1 << 15))
    elif tag == 1 and bits == 24:
        b = np.fromfile(path, np.uint8, n * 3, offset=inicio).reshape(-1, 3).astype(np.int32)
        v = (b[:, 0] << 8) | (b[:, 1] << 16) | (b[:, 2] << 24)  # como ffmpeg: 24 bits arriba de un int32
        x = v.astype(np.float32) * np.float32(1 / (1 << 31))
    elif tag == 1 and bits == 32:
        x = np.fromfile(path, "<i4", n, offset=inicio).astype(np.float32) * np.float32(1 / (1 << 31))
    elif tag == 3 and bits in (32, 64):
        x = np.fromfile(path, "<f4" if bits == 32 else "<f8", n, offset=inicio).astype(np.float32)
    else:
        return None
    return x


def cargar(path: str | Path, sr: int = SR) -> np.ndarray:
    """Devuelve audio estéreo float32 con forma (2, n_muestras)."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"No existe el archivo: {path}")
    x = _leer_wav(path, sr) if path.suffix.lower() in (".wav", ".wave") else None
    if x is None:
        cmd = [_ffmpeg(), "-v", "error", "-i", str(path), "-f", "f32le", "-acodec", "pcm_f32le",
               "-ac", "2", "-ar", str(sr), "-"]
        proc = subprocess.run(cmd, capture_output=True)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg no pudo leer {path}: {proc.stderr.decode(errors='replace')[:500]}")
        x = np.frombuffer(proc.stdout, dtype=np.float32)
    if x.size < sr:
        raise RuntimeError(f"El audio es demasiado corto o está vacío: {path}")
    return x.reshape(-1, 2).T.copy()


def guardar_wav(path: str | Path, x: np.ndarray, sr: int = SR) -> None:
    from scipy.io import wavfile

    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 2 and x.shape[0] == 2:
        x = x.T
    peak = float(np.max(np.abs(x))) or 1.0
    if peak > 0.999:
        x = x * (0.999 / peak)
    wavfile.write(str(path), sr, x)
