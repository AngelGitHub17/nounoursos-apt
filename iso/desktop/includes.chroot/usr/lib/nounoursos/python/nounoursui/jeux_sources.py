"""Centre de jeux : lecture des bibliothèques Steam, Heroic (Epic, GOG, Amazon) et Lutris.

Chaque jeu : {id, nom, source, lancer (commande), jaquette (chemin ou None), temps (minutes),
dernier (horodatage ou 0)}. N'importe pas Qt.
"""
import glob
import json
import os
import re
import sqlite3
import shutil
import tempfile

HOME = os.path.expanduser("~")
OUTILS_STEAM = re.compile(r"(Proton|Steam Linux Runtime|Steamworks Common|SteamVR|Steam Audio)", re.I)


def _vdf(chemin):
    try:
        import vdf
        with open(chemin, encoding="utf-8", errors="replace") as f:
            return vdf.load(f)
    except Exception:
        return {}


def racines_steam():
    out = []
    for r in (f"{HOME}/.steam/steam", f"{HOME}/.local/share/Steam",
              f"{HOME}/.var/app/com.valvesoftware.Steam/.steam/steam",
              f"{HOME}/.var/app/com.valvesoftware.Steam/.local/share/Steam"):
        if os.path.isdir(os.path.join(r, "steamapps")) and os.path.realpath(r) not in [os.path.realpath(x) for x in out]:
            out.append(r)
    return out


def steam():
    jeux = {}
    for racine in racines_steam():
        flatpak = "/.var/app/" in racine
        biblis = {racine}
        lf = _vdf(os.path.join(racine, "steamapps", "libraryfolders.vdf")).get("libraryfolders", {})
        for v in lf.values():
            if isinstance(v, dict) and v.get("path"):
                biblis.add(v["path"])
        temps, derniers = {}, {}
        for lc in glob.glob(os.path.join(racine, "userdata", "*", "config", "localconfig.vdf")):
            apps = (_vdf(lc).get("UserLocalConfigStore", {}).get("Software", {}).get("Valve", {})
                    .get("Steam", {}).get("apps", {}))
            for aid, d in apps.items():
                if isinstance(d, dict):
                    temps[aid] = max(temps.get(aid, 0), int(d.get("Playtime", 0) or 0))
                    derniers[aid] = max(derniers.get(aid, 0), int(d.get("LastPlayed", 0) or 0))
        for b in biblis:
            for acf in glob.glob(os.path.join(b, "steamapps", "appmanifest_*.acf")):
                st = _vdf(acf).get("AppState", {})
                aid, nom = str(st.get("appid", "")), st.get("name", "")
                if not aid or not nom or OUTILS_STEAM.search(nom) or aid in jeux:
                    continue
                cache = os.path.join(racine, "appcache", "librarycache")
                jaq = next((p for p in (f"{cache}/{aid}/library_600x900.jpg", f"{cache}/{aid}_library_600x900.jpg")
                            if os.path.exists(p)), None)
                if not jaq:
                    jaq = next(iter(glob.glob(f"{cache}/{aid}/*/library_600x900.jpg")), None)
                cmd = (["flatpak", "run", "com.valvesoftware.Steam", f"steam://rungameid/{aid}"] if flatpak
                       else ["steam", f"steam://rungameid/{aid}"])
                jeux[aid] = {"id": f"steam:{aid}", "nom": nom, "source": "Steam", "lancer": cmd, "jaquette": jaq,
                             "temps": temps.get(aid, 0), "dernier": derniers.get(aid, int(st.get("LastPlayed", 0) or 0))}
    return list(jeux.values())


def heroic():
    jeux = []
    for base in (f"{HOME}/.config/heroic", f"{HOME}/.var/app/com.heroicgameslauncher.hgl/config/heroic"):
        if not os.path.isdir(base):
            continue
        sources = [("legendary", "Epic", os.path.join(base, "legendaryConfig", "legendary", "installed.json")),
                   ("gog", "GOG", os.path.join(base, "gog_store", "installed.json")),
                   ("nile", "Amazon", os.path.join(base, "nile_config", "nile", "installed.json"))]
        temps = {}
        try:
            with open(os.path.join(base, "store", "timestamp.json"), encoding="utf-8") as f:
                for k, v in json.load(f).items():
                    temps[k] = (int(v.get("totalPlayed", 0) or 0), v.get("lastPlayed", ""))
        except (OSError, ValueError, AttributeError):
            pass
        for runner, nom_source, f in sources:
            try:
                with open(f, encoding="utf-8") as fh:
                    d = json.load(fh)
            except (OSError, ValueError):
                continue
            if isinstance(d, dict) and "installed" in d:
                items = d["installed"]
            elif isinstance(d, dict):
                items = d.values()
            else:
                items = d
            for g in items:
                if not isinstance(g, dict):
                    continue
                app = g.get("app_name") or g.get("appName") or g.get("id")
                nom = g.get("title") or g.get("app_title") or app
                if not app:
                    continue
                t, dern = temps.get(app, (0, ""))
                jeux.append({"id": f"heroic:{runner}:{app}", "nom": nom, "source": nom_source,
                             "lancer": ["xdg-open", f"heroic://launch?appName={app}&runner={runner}"],
                             "jaquette": None, "temps": t, "dernier": 0})
    return jeux


def lutris():
    db = f"{HOME}/.local/share/lutris/pga.db"
    if not os.path.exists(db):
        return []
    tmp = tempfile.mktemp(suffix=".db")
    try:
        shutil.copy(db, tmp)
        con = sqlite3.connect(tmp)
        lignes = con.execute("SELECT id, name, slug, playtime, lastplayed FROM games WHERE installed = 1").fetchall()
        con.close()
    except (OSError, sqlite3.Error):
        return []
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    out = []
    for gid, nom, slug, temps, dernier in lignes:
        jaq = next((p for p in (f"{HOME}/.local/share/lutris/coverart/{slug}.jpg",
                                f"{HOME}/.cache/lutris/coverart/{slug}.jpg") if os.path.exists(p)), None)
        out.append({"id": f"lutris:{gid}", "nom": nom, "source": "Lutris", "lancer": ["lutris", f"lutris:rungameid/{gid}"],
                    "jaquette": jaq, "temps": int((temps or 0) * 60), "dernier": int(dernier or 0)})
    return out


def minecraft():
    out = []
    for desktop, nom in (("minecraft-launcher.desktop", "Minecraft"), ("NounoursLauncher.desktop", "NounoursLauncher"),
                         ("org.prismlauncher.PrismLauncher.desktop", "Prism Launcher (Minecraft)")):
        for d in ("/usr/share/applications", f"{HOME}/.local/share/applications",
                  "/var/lib/flatpak/exports/share/applications"):
            if os.path.exists(os.path.join(d, desktop)):
                out.append({"id": f"app:{desktop}", "nom": nom, "source": "Minecraft",
                            "lancer": ["kioclient", "exec", os.path.join(d, desktop)], "jaquette": None,
                            "temps": 0, "dernier": 0})
                break
    return out


def tous():
    jeux = steam() + heroic() + lutris() + minecraft()
    return sorted(jeux, key=lambda j: (-j["dernier"], j["nom"].lower()))


def lanceurs_installes():
    return {"Steam": bool(shutil.which("steam") or racines_steam()), "Lutris": bool(shutil.which("lutris")),
            "Heroic": os.path.isdir(f"{HOME}/.config/heroic") or bool(shutil.which("heroic"))}
