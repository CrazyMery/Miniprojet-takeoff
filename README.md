
# takeoff_mini-project — Assistant pédagogique décollage (Python)

Mini-projet Python autonome (stdlib uniquement) qui illustre des calculs de base liés au décollage: densité altitude, composantes de vent, estimation simplifiée de distance et décision pédagogique.

## Schémas (rappels)

### Schéma des forces (Lift / Drag / Weight / Thrust)

![Forces sur un avion (portance/traînée/poids/poussée)](forces.gif)

### Schéma vent de travers (principe)

![Vent: décomposition headwind/crosswind](headwind_configuration.png)

Notes:
- Les images ci-dessus sont référencées depuis la racine du projet (`forces.gif` et `headwind_configuration.png`).
- Objectif: illustration pédagogique (pas de valeur réglementaire).

## DISCLAIMER — TRÈS IMPORTANT

**Usage pédagogique uniquement. Ne pas utiliser pour une décision réelle (GO/NO-GO) ni pour la préparation d’un vol réel.**

Ce projet n’est pas un outil opérationnel et ne remplace pas:
- le **POH/AFM** de l’avion
- la réglementation et les procédures
- l’analyse de risque et l’avis d’un instructeur

## Contexte aéronautique (BIA)

- **ISA (International Standard Atmosphere)**: atmosphère standard servant de référence (température/pression selon l’altitude).
- **Pressure Altitude (PA)**: altitude pression (référence 1013 hPa) utilisée pour raisonner sur les performances.
- **Density Altitude (DA)**: altitude « équivalente densité ». Quand la DA augmente (air chaud, altitude, basse pression), les performances se dégradent (distance de décollage plus longue, taux de montée plus faible).
- **METAR**: message météo d’aérodrome. Ici, on se limite au **groupe vent standard** (ex: `12018G28KT`, `VRB03KT`).
- **Vent de face / vent arrière / vent de travers**: projection du vent sur l’axe de piste.

## Fonctionnalités

- Extraction du vent depuis un METAR (format standard `DDDSS[GSS]KT` ou `VRBSSKT`)
- Calcul des composantes:
  - **headwind** (positif = vent de face, négatif = vent arrière)
  - **crosswind** (valeur absolue)
- Calcul de **température ISA** et **densité altitude (DA)** via formules pédagogiques (BIA)
- Estimation simplifiée de **distance de décollage** type avion léger (référence pédagogique inspirée C172)
- Décision pédagogique **GO / ATTENTION / NO-GO** selon des seuils simples
- Deux modes d’utilisation:
  - mode interactif (`python main.py`)
  - mode démonstration (`python main.py --demo`)

## Hypothèses & limites

- Le modèle est **simplifié** et ne remplace pas les tables du POH.
- La distance de base `400 m` est une **référence pédagogique non certifiée** (ordre de grandeur) pour une situation type (ISA/SL, masse « normal », piste dure).
- Les corrections (altitude/température/vent/masse/surface) sont des **approximations** plafonnées pour éviter un optimisme excessif.
- METAR: seule l’information vent standard est extraite; le reste du METAR est ignoré.
- Cas `VRB`: traitement conservateur pédagogique (headwind = 0, crosswind = vitesse du vent).

## Lien avec BIA (théorie → application)

- **Météorologie**
  - lecture d’un METAR (extraction du vent)
  - impact du vent de travers et du vent arrière sur la décision et les performances
- **Connaissance des aéronefs**
  - performances de décollage: dépendances (masse, surface, altitude, température, vent)
  - limites: nécessité de se référer au POH/AFM (le projet ne remplace pas les tables)
- **Mécanique du vol**
  - rappel des forces (poussée, traînée, portance, poids)
  - effets d’un air « moins dense » (DA élevée) sur les performances
- **Facteurs humains / sécurité**
  - usage d’une **marge de sécurité** explicite (principe de prudence)
  - décision pédagogique GO/ATTENTION/NO-GO avec critères simples et compréhensibles

## Installation

- Python **3.10+**
- Aucun package externe (stdlib only)

## Exécution

Mode interactif:
```bash
python main.py
```

Mode démonstration:
```bash
python main.py --demo
```

## Exemple de sortie (extrait)

```text
=== Assistant pédagogique décollage (non opérationnel) ===
DISCLAIMER: usage pédagogique uniquement — ne pas utiliser pour une décision réelle.

METAR: LFXX 271200Z 12018G28KT 9999 SCT020 28/17 Q1013
Vent extrait: 12018G28KT
Piste: RWY 09 (cap ~ 90°)
Composantes: headwind=15.6 kt ; crosswind=9.0 kt

PA: 500 ft ; OAT: 28.0°C
ISA: 14.0°C ; Density Altitude (DA): 2180 ft (approx.)

Distance décollage (modèle pédagogique): 596 m ; majorée (+30%): 775 m
Distance disponible: 900 m ; Surface: hard ; Masse: normal

Décision: GO (pédagogique)
- Critères simplifiés satisfaits (modèle pédagogique)
```

## Captures d’écran (portfolio)

Objectif: montrer le projet « en action » sur ton portfolio.

- **Capture 1 — Mode `--demo`**
  - commande: `python main.py --demo`
  - contenu attendu: résumé complet (vent, composantes, ISA/DA, distance, décision)
- **Capture 2 — Cas NO-GO (distance insuffisante)**
  - exemple: même METAR que la démo, mais **piste disponible plus courte** (ex: 500 m)
  - en mode interactif, tu peux entrer les valeurs et capturer la décision `NO-GO (pédagogique)`
- **Capture 3 — Cas vent arrière**
  - choisir une piste opposée au vent pour obtenir un **headwind négatif**
  - exemple simple: METAR avec `12010KT` et piste `27` (≈ 270°) → vent arrière

Astuce portfolio: tu peux enregistrer tes captures sous:
- `docs/screenshots/01_demo.png`
- `docs/screenshots/02_no_go.png`
- `docs/screenshots/03_vent_arriere.png`

Puis les afficher dans ce README (optionnel):

```markdown
![Mode demo](docs/screenshots/01_demo.png)
![Cas NO-GO](docs/screenshots/02_no_go.png)
![Cas vent arrière](docs/screenshots/03_vent_arriere.png)
```

## Structure du projet

- `takeoff_mini-project/main.py`
  - fonctions de conversion, parsing METAR, calculs vent/ISA/DA, estimation distance, décision
  - CLI via `argparse` (interactif + `--demo`)

- `takeoff_mini-project/README.md`
  - documentation et limites

## Pistes d’amélioration

- Interpolation sur tables POH (distance vs PA/OAT/masse/vent/surface)
- Prise en compte d’obstacles, pente de piste, état piste (wet/soft), volets, altitude-pression via QNH, etc.
- Parsing METAR plus complet (variabilité `dddVddd`, unités m/s, rafales complexes, etc.)
- Récupération METAR en ligne (avec mode hors-ligne), en restant prudent sur la fiabilité
- Ajout de tests unitaires (`unittest`) et d’une validation d’entrées plus systématique
- Modularisation si le projet grandit (ex: `meteo.py`, `perf.py`)

## Ce que ce projet démontre

- **Modélisation**: hypothèses explicites, corrections composées et plafonnées
- **Data parsing**: extraction robuste d’un motif dans une chaîne METAR « bruitée »
- **Rigueur & sécurité**: disclaimer, limites annoncées, gestion d’erreurs
- **Qualité logicielle**: code lisible, fonctions testables, CLI propre, zéro dépendance
