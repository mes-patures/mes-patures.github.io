#!/usr/bin/env python3
"""L'index phytosanitaire de Pâtures, fait du catalogue E-Phy de l'Anses.

Lit le jeu officiel de data.gouv.fr (Licence Ouverte), garde ce qui permet de
reconnaître un produit AUTORISÉ — ses noms, son numéro, ses fonctions, ses
substances — et rien de ses usages, doses ou délais. Écrit trois fichiers :
  index.json       l'index que l'application lit ;
  manifeste.json   sa révision et son empreinte ;
  origine.json     l'archive dont il vient, et ce qui a été écarté.

    python3 pages/outils/index_phyto.py assets/ephy

Un schéma, un statut ou un effectif inattendu arrête tout : rien n'est alors
écrit, et l'édition précédente reste. Python 3.11 ou plus, sans dépendance.
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

JEU = "575e9fac88ee38072a640390"
ANSES = "534fff50a3a7292c64a77cc0"
API = f"https://www.data.gouv.fr/api/1/datasets/{JEU}/"
SOURCE = "Données E-Phy - Anses"
LICENCES = {"fr-lo", "lov2", "fr-lo-2.0"}
ARCHIVE = re.compile(r"decisionamm-intrant-format-csv-(\d{8})-utf-?8\.zip", re.I)
TAILLE_INDEX = 1_000_000

# Les natures reprises ; les matières fertilisantes et les mélanges sont lus,
# comptés et laissés ; toute autre arrête la lecture.
TYPES = {"PPP", "ADJUVANT", "PRODUIT-MIXTE"}
AUTRES_TYPES = {"MFSC", "MELANGE"}
PRODUITS = ("type produit", "numero AMM", "nom produit", "seconds noms commerciaux",
            "fonctions", "gamme usage", "mentions autorisees", "Substances actives",
            "Etat d’autorisation", "Date de retrait du produit")
PERMIS = ("N° Permis", "Nom du produit", "Etat d’autorisation", "N° AMM de référence français")
GAMMES = {"Professionnel": "P", "Amateur / emploi autorisé dans les jardins": "J", "": ""}
MENTIONS = {"Liste biocontrôle": "B", "Utilisable en agriculture biologique": "A"}


def exiger(condition, message):
    if not condition:
        raise ValueError(message)


def empreinte(octets):
    return hashlib.sha256(octets).hexdigest()


def json_octets(objet):
    """Toujours le même texte pour les mêmes données."""
    texte = json.dumps(objet, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return (texte + "\n").encode()


# ── La source ────────────────────────────────────────────────────────────────


class SansRedirection(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def obtenir(url, limite):
    requete = urllib.request.Request(url, headers={"User-Agent": "index-phyto/1.0"})
    with urllib.request.build_opener(SansRedirection).open(requete, timeout=60) as r:
        exiger(r.status == 200, "Réponse incomplète")
        octets = r.read(limite + 1)
    exiger(0 < len(octets) <= limite, "Taille de la réponse inattendue")
    return octets


def choisir(meta, aujourdhui):
    """L'archive UTF-8 la plus récente du jeu de l'Anses : son jour, sa révision
    (l'instant de sa mise en ligne, en millisecondes) et sa description."""
    exiger(meta["id"] == JEU and meta["organization"]["id"] == ANSES
           and meta["license"] in LICENCES, "Jeu, éditeur ou licence inattendus")
    editions = []
    for r in meta["resources"]:
        m = ARCHIVE.fullmatch(r["title"])
        if not m:
            continue
        u = urllib.parse.urlsplit(r["url"])
        exiger(u.scheme == "https" and u.netloc == "static.data.gouv.fr"
               and u.path.startswith("/resources/") and not u.query and not u.fragment
               and u.path.split("/")[-1] == r["title"], "Adresse de l'archive inattendue")
        jour = dt.datetime.strptime(m[1], "%Y%m%d").date()
        maj = dt.datetime.fromisoformat(r["last_modified"])
        exiger(maj.tzinfo and jour <= aujourdhui
               and maj.date() <= aujourdhui + dt.timedelta(days=1)
               and abs((maj.date() - jour).days) <= 7, "Date de l'archive inattendue")
        editions.append((jour.isoformat(), int(maj.timestamp() * 1000), r))
    exiger(editions, "Aucune archive UTF-8 dans le jeu")
    derniere = max(editions, key=lambda e: e[:2])
    exiger(sum(e[:2] == derniere[:2] for e in editions) == 1, "Deux archives de la même édition")
    return derniere


def verifier_archive(octets, ressource):
    """L'archive est, octet pour octet, celle que data.gouv.fr décrit."""
    exiger(0 < len(octets) == ressource["filesize"] <= 16_000_000, "Taille de l'archive")
    algo = ressource["checksum"]["type"]
    exiger(algo in {"sha1", "sha256", "sha512"}, "Somme de contrôle inconnue")
    somme = hashlib.new(algo, octets, usedforsecurity=False).hexdigest()
    exiger(somme == ressource["checksum"]["value"], "Archive différente de celle de data.gouv.fr")


def lire(archive, nom, colonnes):
    """Les lignes d'une table de l'archive, sans rien écrire sur le disque."""
    membres = [i for i in archive.infolist() if i.filename == nom]
    exiger(len(membres) == 1 and 0 < membres[0].file_size <= 12_000_000, f"Table {nom}")
    with archive.open(membres[0]) as fichier:
        lignes = csv.reader(io.TextIOWrapper(fichier, encoding="utf-8-sig", newline=""),
                            delimiter=";", strict=True)
        entete = [c.strip() for c in next(lignes)]
        exiger(all(entete.count(c) == 1 for c in colonnes), f"Colonnes de {nom}")
        for n, ligne in enumerate(lignes, 2):
            if not ligne:
                continue
            exiger(len(ligne) == len(entete), f"{nom}, ligne {n}")
            valeurs = dict(zip(entete, (v.strip() for v in ligne)))
            exiger(valeurs["Etat d’autorisation"] in {"AUTORISE", "RETIRE"}, "Statut inconnu")
            yield valeurs


# ── L'index ──────────────────────────────────────────────────────────────────


def numero(texte):
    exiger(re.fullmatch("[0-9]{7}", texte), "Numéro inattendu")
    return texte


def libelle(texte, limite=100):
    """Un texte sur une ligne, ses espaces réduites."""
    exiger(not re.search(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", texte), "Caractère de contrôle")
    texte = " ".join(texte.split())
    exiger(0 < len(texte) <= limite, "Texte vide ou trop long")
    return texte


def parties(texte):
    """« A | B | A » : A et B, une fois chacun."""
    return list(dict.fromkeys(libelle(t) for t in texte.split("|") if t.strip()))


def extraire(octets, date, revision):
    """L'index, et le compte de ce qui a été gardé ou écarté."""
    comptes = collections.Counter()
    produits, vus, copies = {}, set(), {}
    with zipfile.ZipFile(io.BytesIO(octets)) as z:
        exiger(len(z.infolist()) <= 60, "Trop de fichiers dans l'archive")
        for r in lire(z, "produits_utf8.csv", PRODUITS):
            nature = r["type produit"]
            exiger(nature in TYPES | AUTRES_TYPES, "Nature de produit inconnue")
            if nature not in TYPES:
                comptes["hors_perimetre"] += 1
                continue
            n = numero(r["numero AMM"])
            exiger(n not in vus, "Numéro d'AMM en double")
            vus.add(n)
            if r["Etat d’autorisation"] != "AUTORISE":
                comptes["amm_retires"] += 1
                continue
            if r["Date de retrait du produit"]:
                comptes["amm_date_retrait"] += 1
                continue
            nom = libelle(r["nom produit"])
            autres = [a for a in parties(r["seconds noms commerciaux"]) if a != nom]
            fonctions = parties(r["fonctions"])
            exiger(len(autres) <= 64 and len(fonctions) <= 24, "Trop de valeurs")
            mentions = "".join(MENTIONS.get(m, "") for m in parties(r["mentions autorisees"]))
            composition = r["Substances actives"]
            produits[n] = [n, nom, autres, fonctions, GAMMES[r["gamme usage"]],
                           "".join(sorted(mentions)),
                           libelle(composition, 2000) if composition else ""]
            comptes[nature] += 1
            comptes["autres_noms"] += len(autres)
        # Un permis de commerce parallèle a une ligne par produit importé.
        for r in lire(z, "permis_de_commerce_parallele_utf8.csv", PERMIS):
            n = numero(r["N° Permis"])
            copie = (r["Nom du produit"], r["Etat d’autorisation"],
                     r["N° AMM de référence français"])
            exiger(copies.setdefault(n, copie) == copie, "Permis contradictoire")
    permis = []
    for n, (nom, etat, reference) in sorted(copies.items()):
        if etat != "AUTORISE":
            comptes["pcp_retires"] += 1
        elif reference not in produits:
            comptes["pcp_reference_ecartee"] += 1
        elif "\x8f" in nom:
            comptes["pcp_nom_illisible"] += 1
        else:
            permis.append([n, libelle(nom), reference])
    comptes["PCP"] = len(permis)
    comptes["total"] = len(produits) + len(permis)
    index = {"schema": 1, "source": SOURCE, "date": date, "revision": revision,
             "amm": [produits[n] for n in sorted(produits)], "permis": permis}
    return index, dict(sorted(comptes.items()))


def construire(meta, octets, aujourdhui):
    date, revision, ressource = choisir(meta, aujourdhui)
    verifier_archive(octets, ressource)
    index, comptes = extraire(octets, date, revision)
    exiger(1200 <= comptes.get("PPP", 0) <= 5000 and 600 <= comptes["PCP"] <= 5000
           and comptes["total"] <= 9000 and comptes.get("autres_noms", 0) >= 1000,
           "Effectifs inattendus : regarder l'archive avant de publier")
    exiger({"Herbicide", "Fongicide", "Insecticide"} <= {f for a in index["amm"] for f in a[3]}
           and any("B" in a[5] for a in index["amm"]) and any("A" in a[5] for a in index["amm"]),
           "Fonctions ou mentions absentes")
    texte = json_octets(index)
    exiger(len(texte) <= TAILLE_INDEX, "Index trop grand")
    manifeste = {"schema": 1, "date": date, "revision": revision,
                 "sha256": empreinte(texte), "nombre": comptes["total"]}
    origine = {"source": SOURCE, "date": date, "jeu": API, "licence": meta["license"],
               "archive": ressource["url"], "sha256_archive": empreinte(octets),
               "comptes": comptes}
    return texte, manifeste, origine


def publier(dossier, texte, manifeste, origine):
    """Remplace l'édition du dossier, jamais par une plus ancienne ni par une
    autre version de la même ; une chute de plus de 15 % se regarde d'abord."""
    dossier.mkdir(parents=True, exist_ok=True)
    en_place = dossier / "manifeste.json"
    if en_place.exists():
        avant = json.loads(en_place.read_bytes())
        exiger((manifeste["date"], manifeste["revision"]) >= (avant["date"], avant["revision"]),
               "Édition plus ancienne que celle en place")
        exiger(manifeste["revision"] > avant["revision"]
               or manifeste["sha256"] == avant["sha256"], "Même révision, autre contenu")
        exiger(manifeste["nombre"] >= avant["nombre"] * 0.85, "Chute du nombre de produits")
    # Le manifeste en dernier : il ne nomme jamais un index absent.
    for nom, octets in [("index.json", texte), ("origine.json", json_octets(origine)),
                        ("manifeste.json", json_octets(manifeste))]:
        provisoire = dossier / f"{nom}.part"
        provisoire.write_bytes(octets)
        os.replace(provisoire, dossier / nom)


def main():
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("dossier", type=Path)
    options.add_argument("--meta", type=Path, help="la description du jeu, déjà téléchargée")
    options.add_argument("--archive", type=Path, help="son archive, déjà téléchargée")
    o = options.parse_args()
    aujourdhui = dt.datetime.now(dt.timezone.utc).date()
    meta = json.loads(o.meta.read_bytes() if o.meta else obtenir(API, 2_000_000))
    ressource = choisir(meta, aujourdhui)[2]
    octets = o.archive.read_bytes() if o.archive else obtenir(ressource["url"], 16_000_000)
    texte, manifeste, origine = construire(meta, octets, aujourdhui)
    publier(o.dossier, texte, manifeste, origine)
    print(json.dumps({**manifeste, **origine["comptes"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
