"""Studio créateur NounoursOS : enregistrer, couper, titrer et exporter une vidéo en quelques clics.

Pensé pour les vidéos YouTube, Shorts/TikTok et les extraits de live : on choisit le début et la fin,
on ajoute un titre et (si on veut) son logo, et on exporte au bon format. Tout passe par ffmpeg ;
la construction de la commande (`commande_export`) est une fonction pure, testée sans Qt.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

POLICES = ["/usr/share/fonts/opentype/inter/Inter-Bold.otf", "/usr/share/fonts/truetype/inter/Inter-Bold.ttf",
           "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]

FORMATS = {
    "youtube": ("YouTube / vidéo classique (1080p, 16:9)", ".mp4"),
    "vertical": ("Shorts, TikTok, Reels (vertical 9:16)", ".mp4"),
    "carre": ("Carré (Instagram, 1:1)", ".mp4"),
    "original": ("Taille d'origine", ".mp4"),
    "gif": ("GIF animé (court, sans son)", ".gif"),
    "audio": ("Son seulement (MP3)", ".mp3"),
}


def police():
    return next((p for p in POLICES if os.path.exists(p)), None)


def infos(fichier):
    """Durée (s), largeur, hauteur et présence de son, via ffprobe."""
    r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", fichier],
                       capture_output=True, text=True, timeout=30)
    d = json.loads(r.stdout or "{}")
    video = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    return {"duree": float(d.get("format", {}).get("duration", 0) or 0),
            "largeur": int(video.get("width", 0) or 0), "hauteur": int(video.get("height", 0) or 0),
            "son": any(s.get("codec_type") == "audio" for s in d.get("streams", []))}


def _titre_filtre(fichier_texte, taille, duree=3.5):
    """Titre centré en bas, avec un bandeau, qui apparaît puis s'efface."""
    p = police()
    fonte = f"fontfile='{p}':" if p else ""
    alpha = f"if(lt(t,0.4),t/0.4,if(lt(t,{duree - 0.5}),1,max(0,({duree}-t)/0.5)))"
    return (f"drawtext={fonte}textfile='{fichier_texte}':reload=0:fontsize={taille}:fontcolor=white:"
            f"box=1:boxcolor=0x1B1329@0.72:boxborderw={taille // 2}:x=(w-text_w)/2:y=h-text_h-h/9:"
            f"alpha='{alpha}':enable='lt(t,{duree})'")


def commande_export(source, sortie, format_="youtube", debut=0.0, fin=None, titre="", logo=None,
                    normaliser=False, son=True, dossier_tmp=None):
    """Commande ffmpeg (liste) pour exporter `source` vers `sortie`. Renvoie (commande, fichiers temporaires)."""
    if format_ not in FORMATS:
        raise ValueError("format inconnu")
    temporaires = []
    cmd = ["ffmpeg", "-hide_banner", "-y", "-nostdin", "-progress", "pipe:1", "-nostats"]
    if debut > 0:
        cmd += ["-ss", f"{debut:.3f}"]
    if fin is not None and fin > debut:
        cmd += ["-t", f"{fin - debut:.3f}"]
    cmd += ["-i", source]
    if logo and format_ not in ("audio",):
        cmd += ["-i", logo]

    if format_ == "audio":
        filtres_a = ["loudnorm=I=-14:TP=-1.5:LRA=11"] if normaliser else []
        cmd += ["-vn"] + (["-af", ",".join(filtres_a)] if filtres_a else []) + ["-c:a", "libmp3lame", "-q:a", "2", sortie]
        return cmd, temporaires

    # Chaîne vidéo : mise au format, puis titre, puis logo
    if format_ == "youtube":
        graphe = "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1[v0]"
        taille = 64
    elif format_ in ("vertical", "carre"):
        L, H = (1080, 1920) if format_ == "vertical" else (1080, 1080)
        # Fond : la même vidéo agrandie et floutée ; devant : la vidéo entière
        graphe = (f"[0:v]split=2[f][a];[f]scale={L}:{H}:force_original_aspect_ratio=increase,crop={L}:{H},"
                  f"boxblur=24:2,eq=brightness=-0.08[fond];[a]scale={L}:{H}:force_original_aspect_ratio=decrease[av];"
                  f"[fond][av]overlay=(W-w)/2:(H-h)/2,setsar=1[v0]")
        taille = 72
    elif format_ == "gif":
        graphe = "[0:v]fps=12,scale=640:-2:flags=lanczos[v0]"
        taille = 30
    else:
        graphe = "[0:v]scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1[v0]"
        taille = 56
    dernier = "v0"
    if titre.strip():
        fd, chemin = tempfile.mkstemp(prefix="studio-titre-", suffix=".txt", dir=dossier_tmp)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(titre.strip())
        temporaires.append(chemin)
        graphe += f";[{dernier}]{_titre_filtre(chemin, taille)}[v1]"
        dernier = "v1"
    if logo:
        graphe += (f";[1:v]scale=-1:'min(ih,{max(60, taille * 2)})'[logo];"
                   f"[{dernier}][logo]overlay=W-w-32:32[v2]")
        dernier = "v2"
    if format_ == "gif":
        graphe += f";[{dernier}]split[g1][g2];[g1]palettegen=max_colors=160[pal];[g2][pal]paletteuse=dither=sierra2_4a[vf]"
        dernier = "vf"
    cmd += ["-filter_complex", graphe, "-map", f"[{dernier}]"]
    if format_ == "gif":
        cmd += ["-loop", "0", sortie]
        return cmd, temporaires
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    if son:
        cmd += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "192k"]
        if normaliser:
            cmd += ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11"]
    cmd += [sortie]
    return cmd, temporaires


def miniature(source, instant, sortie, titre=""):
    """Image fixe (miniature YouTube 1280x720) avec un grand titre."""
    filtres = "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720"
    temporaires = []
    if titre.strip():
        fd, chemin = tempfile.mkstemp(prefix="studio-mini-", suffix=".txt")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(titre.strip())
        temporaires.append(chemin)
        p = police()
        fonte = f"fontfile='{p}':" if p else ""
        filtres += (f",drawtext={fonte}textfile='{chemin}':fontsize=92:fontcolor=white:borderw=6:bordercolor=0x1B1329:"
                    f"x=(w-text_w)/2:y=h-text_h-60")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-y", "-nostdin", "-ss", f"{instant:.2f}", "-i", source,
                        "-frames:v", "1", "-vf", filtres, sortie], capture_output=True, text=True)
    for t in temporaires:
        os.unlink(t)
    return r.returncode == 0


def nom_sortie(source, format_):
    base = os.path.splitext(os.path.basename(source))[0]
    dossier = os.path.expanduser("~/Vidéos") if os.path.isdir(os.path.expanduser("~/Vidéos")) else \
        os.path.dirname(source)
    suffixe = {"vertical": " (vertical)", "carre": " (carré)", "gif": "", "audio": ""}.get(format_, " (montage)")
    chemin = os.path.join(dossier, base + suffixe + FORMATS[format_][1])
    n = 2
    while os.path.exists(chemin):
        chemin = os.path.join(dossier, f"{base}{suffixe} {n}{FORMATS[format_][1]}")
        n += 1
    return chemin


def temps(s):
    s = max(0, s)
    return f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}" if s >= 3600 else \
        f"{int(s // 60)}:{s % 60:05.2f}"


def main():
    from .studio_ui import main as ui
    return ui()
