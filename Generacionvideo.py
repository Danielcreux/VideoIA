#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import requests
import base64
import tempfile
import argparse
from pathlib import Path

from moviepy import (
    ImageClip,
    AudioFileClip,
    concatenate_videoclips,
    CompositeAudioClip
)

from PIL import Image, ImageDraw, ImageFont
from gtts import gTTS


# ================= CONFIG =================

STABILITY_API_KEY = os.getenv("STABILITY_API_KEY")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
VOICE_ID = "nPczCjzI2devNBz1zQrb"

TAMANO_IMAGEN = (1024, 1024)
MUSICA_FONDO = None
FPS = 24

# =========================================


# ---------- IMAGEN ----------

def generar_imagen_stability(prompt, output_path):
    if not STABILITY_API_KEY:
        return False

    url = "https://api.stability.ai/v1/generation/stable-diffusion-xl-1024-v1-0/text-to-image"

    headers = {
        "Authorization": f"Bearer {STABILITY_API_KEY}",
        "Content-Type": "application/json",
    }

    body = {
        "text_prompts": [{"text": prompt}],
        "cfg_scale": 7,
        "height": TAMANO_IMAGEN[1],
        "width": TAMANO_IMAGEN[0],
        "samples": 1,
        "steps": 30,
    }

    try:
        resp = requests.post(url, headers=headers, json=body, timeout=60)
        resp.raise_for_status()

        data = resp.json()
        image_data = base64.b64decode(data["artifacts"][0]["base64"])

        with open(output_path, "wb") as f:
            f.write(image_data)

        return True

    except Exception as e:
        print(f"[ERROR] Stability: {e}")
        return False


def generar_imagen_placeholder(texto, output_path):
    img = Image.new("RGB", TAMANO_IMAGEN, (30, 30, 30))
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype("arial.ttf", 40)
    except:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), texto, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]

    pos = ((TAMANO_IMAGEN[0] - w) // 2,
           (TAMANO_IMAGEN[1] - h) // 2)

    draw.text(pos, texto, fill="white", font=font)
    img.save(output_path)


# ---------- AUDIO ----------

def generar_audio_elevenlabs(texto, output_path):
    if not ELEVENLABS_API_KEY:
        return False

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}"

    headers = {
        "Accept": "audio/mpeg",
        "Content-Type": "application/json",
        "xi-api-key": ELEVENLABS_API_KEY
    }

    data = {
        "text": texto,
        "model_id": "eleven_multilingual_v2",
    }

    try:
        resp = requests.post(url, json=data, headers=headers)
        resp.raise_for_status()

        with open(output_path, "wb") as f:
            f.write(resp.content)

        return True

    except Exception as e:
        print(f"[ERROR] ElevenLabs: {e}")
        return False


def generar_audio_gtts(texto, output_path):
    tts = gTTS(text=texto, lang="es", slow=False)
    tts.save(output_path)


# ---------- VIDEO ----------

def crear_video_ia(guion, output_filename):
    temp_dir = Path(tempfile.mkdtemp())
    clips = []

    try:
        for i, frase in enumerate(guion):
            print(f"[{i+1}/{len(guion)}] {frase[:50]}...")

            img_path = temp_dir / f"img_{i}.png"
            audio_path = temp_dir / f"audio_{i}.mp3"

            # Imagen
            if not generar_imagen_stability(frase, img_path):
                generar_imagen_placeholder(frase, img_path)

            # Audio
            if not generar_audio_elevenlabs(frase, audio_path):
                generar_audio_gtts(frase, audio_path)

            # Crear clip
            audio_clip = AudioFileClip(str(audio_path))
            img_clip = ImageClip(str(img_path)).with_duration(audio_clip.duration)
            video_clip = img_clip.with_audio(audio_clip)

            clips.append(video_clip)

        print("Concatenando clips...")
        final_video = concatenate_videoclips(clips, method="compose")

        # Música fondo
        if MUSICA_FONDO and Path(MUSICA_FONDO).exists():
            musica = AudioFileClip(MUSICA_FONDO).with_volume_scaled(0.3)
            musica = musica.with_duration(final_video.duration)

            audio_final = CompositeAudioClip([final_video.audio, musica])
            final_video = final_video.with_audio(audio_final)

        print("Exportando...")
        final_video.write_videofile(
            output_filename,
            codec="libx264",
            audio_codec="aac",
            fps=FPS
        )

        print("✔ Video generado con éxito")

    finally:
        # Cerrar clips correctamente
        for clip in clips:
            clip.close()

        # Limpiar temporales
        for f in temp_dir.iterdir():
            f.unlink()
        temp_dir.rmdir()


# ---------- CLI ----------

def main():
    parser = argparse.ArgumentParser(description="Generador de video IA")
    parser.add_argument("--frase", "-f", help="Frase única")
    parser.add_argument("--guion", "-g", help="Archivo txt con frases")
    parser.add_argument("--output", "-o", default="video_final.mp4")

    args = parser.parse_args()

    if args.frase:
        guion = [args.frase]
    elif args.guion:
        with open(args.guion, "r", encoding="utf-8") as f:
            guion = [l.strip() for l in f if l.strip()]
    else:
        print("Introduce frases (enter vacío para terminar):")
        guion = []
        while True:
            linea = input()
            if not linea:
                break
            guion.append(linea)

    if not guion:
        print("No hay frases.")
        return

    crear_video_ia(guion, args.output)


if __name__ == "__main__":
    main()