
# DISCLAIMER — USAGE PÉDAGOGIQUE UNIQUEMENT
# Ce programme est un assistant pédagogique non opérationnel. Il ne doit PAS être utilisé
# pour la préparation d’un vol réel ni pour une décision réelle de décollage (GO/NO-GO).
# Référez-vous toujours aux documents officiels (POH/AFM), aux procédures et à un instructeur.

from __future__ import annotations

import argparse
import math
import re
import sys
from typing import Any


def ft_to_m(ft: float) -> float:
    """Convertit des pieds (ft) en mètres (m)."""

    return ft * 0.3048


def kt_to_mps(kt: float) -> float:
    """Convertit des nœuds (kt) en mètres par seconde (m/s)."""

    return kt * 0.514444


def rwy_to_heading(rwy_str: str) -> int:
    """Convertit un identifiant de piste en cap (degrés).

    Exemples:
    - "09" -> 90
    - "27" -> 270
    - "18" -> 180
    - "36" -> 360

    Règles:
    - accepte "9" comme "09"
    - lève ValueError si invalide (non numérique ou hors 1..36)
    """

    s = rwy_str.strip()
    if not s.isdigit():
        raise ValueError("Piste invalide: doit être numérique (ex: 09, 27, 36).")

    n = int(s)
    if n < 1 or n > 36:
        raise ValueError("Piste invalide: le numéro doit être compris entre 1 et 36.")

    heading = n * 10
    return 360 if heading == 360 else heading


_WIND_RE = re.compile(
    r"\b(?P<dir>\d{3}|VRB)"
    r"(?P<speed>\d{2,3})"
    r"(?:G(?P<gust>\d{2,3}))?"
    r"KT\b"
)


def parse_metar_wind(metar: str) -> dict[str, Any]:
    """Extrait le groupe vent standard d'un METAR.

    Format reconnu:
    - DDDSSKT
    - DDDSSGSSKT
    - VRBSSKT

    Exemples:
    - "12018G28KT" -> {"dir":120, "speed":18, "gust":28}
    - "VRB03KT" -> {"dir":None, "speed":3, "gust":None, "variable":True}

    Si pas trouvé: lève ValueError avec message clair.

    Note: parsing volontairement limité au groupe vent standard, mais robuste à la présence
    d'espaces/texte autour.
    """

    m = _WIND_RE.search(metar.upper())
    if not m:
        raise ValueError(
            "Groupe vent non trouvé dans le METAR. Attendu: DDDSSKT, DDDSSGSSKT ou VRBSSKT."
        )

    dir_raw = m.group("dir")
    speed = int(m.group("speed"))
    gust_raw = m.group("gust")
    gust = int(gust_raw) if gust_raw is not None else None

    if dir_raw == "VRB":
        return {"dir": None, "speed": speed, "gust": gust, "variable": True}

    wind_dir = int(dir_raw)
    if wind_dir < 0 or wind_dir > 360:
        raise ValueError("Direction de vent METAR invalide (0..360 attendu).")

    return {"dir": wind_dir, "speed": speed, "gust": gust, "variable": False}


def wind_components(
    wind_dir: int | None, wind_speed: float, runway_heading: int
) -> dict[str, float]:
    """Calcule les composantes de vent par rapport à l'axe de piste.

    Retour:
    - {"headwind": ..., "crosswind": ...} en knots
    - headwind positif = vent de face, négatif = vent arrière
    - crosswind = valeur absolue

    Cas VRB (wind_dir=None): hypothèse conservatrice pédagogique:
    - headwind = 0
    - crosswind = wind_speed
    """

    if wind_speed < 0:
        raise ValueError("Vitesse de vent invalide (doit être >= 0).")
    if runway_heading < 1 or runway_heading > 360:
        raise ValueError("Cap piste invalide (1..360).")

    if wind_dir is None:
        return {"headwind": 0.0, "crosswind": float(wind_speed)}

    diff = abs(wind_dir - runway_heading) % 360
    if diff > 180:
        diff = 360 - diff

    rad = math.radians(diff)
    headwind = wind_speed * math.cos(rad)
    crosswind = abs(wind_speed * math.sin(rad))

    if abs(headwind) < 1e-9:
        headwind = 0.0
    if abs(crosswind) < 1e-9:
        crosswind = 0.0

    return {"headwind": float(headwind), "crosswind": float(crosswind)}


def isa_temperature(pressure_altitude_ft: float) -> float:
    """Température ISA (°C) en fonction de la Pressure Altitude (ft).

    Modèle BIA simplifié:
    ISA_T = 15 - 2*(PA/1000)
    """

    return 15.0 - 2.0 * (pressure_altitude_ft / 1000.0)


def density_altitude_ft(pressure_altitude_ft: float, oat_c: float) -> float:
    """Estime la Density Altitude (ft).

    Modèle pédagogique:
    DA ≈ PA + 120*(OAT - ISA_T)
    """

    isa_t = isa_temperature(pressure_altitude_ft)
    return pressure_altitude_ft + 120.0 * (oat_c - isa_t)


def estimate_takeoff_distance_m(
    base_distance_m: float,
    pressure_altitude_ft: float,
    oat_c: float,
    headwind_kt: float,
    mass_category: str,
    surface: str,
    safety_margin: float,
) -> dict[str, Any]:
    """Estime une distance de décollage (modèle pédagogique simplifié mais cohérent).

    Référence:
    - base_distance_m = 400 m (C172 pédagogique, ISA/SL, masse "normal", piste dure)

    Corrections appliquées:
    - altitude: +10% par 1000 ft de PA
    - température: +10% par +10°C au-dessus ISA
      si OAT < ISA: réduction légère plafonnée à -5% (pour éviter un optimisme excessif)
    - vent:
      * vent de face: -5% par 5 kt (cap -20%)
      * vent arrière: +10% par 5 kt (cap +30%)
    - mass_category ∈ {"light","normal","heavy"} => -10%, 0%, +15%
    - surface ∈ {"hard","grass"} => 0%, +15%
    - safety_margin: multiplicateur final (ex 0.30 => +30%)

    Retour:
    - distance_estimee_m
    - distance_majoree_m
    - details_corrections: liste de lignes expliquant les corrections appliquées
    """

    if base_distance_m <= 0:
        raise ValueError("La distance de base doit être > 0.")
    if safety_margin < 0:
        raise ValueError("La marge de sécurité doit être >= 0.")
    if surface not in {"hard", "grass"}:
        raise ValueError("Surface invalide: choisir 'hard' ou 'grass'.")
    if mass_category not in {"light", "normal", "heavy"}:
        raise ValueError("Masse invalide: choisir 'light', 'normal' ou 'heavy'.")

    details: list[str] = []
    factor = 1.0

    alt_pct = 0.10 * (pressure_altitude_ft / 1000.0)
    factor *= 1.0 + alt_pct
    details.append(f"Altitude: +{alt_pct * 100:.1f}% (PA={pressure_altitude_ft:.0f} ft)")

    isa_t = isa_temperature(pressure_altitude_ft)
    delta_t = oat_c - isa_t
    if delta_t > 0:
        temp_pct = 0.10 * (delta_t / 10.0)
        factor *= 1.0 + temp_pct
        details.append(
            "Température: "
            f"+{temp_pct * 100:.1f}% (OAT {oat_c:.1f}°C, ISA {isa_t:.1f}°C, Δ={delta_t:.1f}°C)"
        )
    else:
        # Réduction légère et plafonnée (max -5%) pour stabiliser le modèle.
        temp_pct = max(-0.05, 0.01 * (delta_t / 10.0))
        factor *= 1.0 + temp_pct
        if temp_pct < 0:
            details.append(
                "Température: "
                f"{temp_pct * 100:.1f}% (OAT {oat_c:.1f}°C sous ISA {isa_t:.1f}°C, plafonné à -5%)"
            )
        else:
            details.append(f"Température: +0.0% (OAT {oat_c:.1f}°C <= ISA {isa_t:.1f}°C)")

    if headwind_kt > 0:
        wind_pct = -0.05 * (headwind_kt / 5.0)
        wind_pct = max(wind_pct, -0.20)
        factor *= 1.0 + wind_pct
        details.append(
            f"Vent de face: {wind_pct * 100:.1f}% (headwind={headwind_kt:.1f} kt, cap -20%)"
        )
    elif headwind_kt < 0:
        tailwind = abs(headwind_kt)
        wind_pct = 0.10 * (tailwind / 5.0)
        wind_pct = min(wind_pct, 0.30)
        factor *= 1.0 + wind_pct
        details.append(
            f"Vent arrière: +{wind_pct * 100:.1f}% (tailwind={tailwind:.1f} kt, cap +30%)"
        )
    else:
        details.append("Vent: +0.0% (vent nul dans l'axe piste)")

    mass_map = {"light": -0.10, "normal": 0.0, "heavy": 0.15}
    mass_pct = mass_map[mass_category]
    factor *= 1.0 + mass_pct
    if mass_pct >= 0:
        details.append(f"Masse: +{mass_pct * 100:.1f}% ({mass_category})")
    else:
        details.append(f"Masse: {mass_pct * 100:.1f}% ({mass_category})")

    surface_map = {"hard": 0.0, "grass": 0.15}
    surf_pct = surface_map[surface]
    factor *= 1.0 + surf_pct
    details.append(f"Surface: +{surf_pct * 100:.1f}% ({surface})")

    distance_estimee_m = base_distance_m * factor
    distance_majoree_m = distance_estimee_m * (1.0 + safety_margin)
    details.append(f"Marge sécurité: +{safety_margin * 100:.0f}% (appliquée à la fin)")

    return {
        "distance_estimee_m": float(distance_estimee_m),
        "distance_majoree_m": float(distance_majoree_m),
        "details_corrections": details,
    }


def go_nogo(
    distance_available_m: float,
    distance_majoree_m: float,
    crosswind_kt: float,
    headwind_kt: float,
) -> dict[str, Any]:
    """Décision pédagogique GO / ATTENTION / NO-GO basée sur seuils simples."""

    reasons: list[str] = []

    if distance_majoree_m > distance_available_m:
        reasons.append(
            f"Distance majorée {distance_majoree_m:.0f} m > distance disponible {distance_available_m:.0f} m"
        )
        return {"decision": "NO-GO (pédagogique)", "reasons": reasons}

    if crosswind_kt > 15:
        reasons.append(f"Vent de travers élevé: {crosswind_kt:.1f} kt (> 15 kt)")
        return {"decision": "ATTENTION (vent de travers élevé)", "reasons": reasons}

    if headwind_kt < -5:
        reasons.append(f"Vent arrière: {abs(headwind_kt):.1f} kt (<-5 kt)")
        return {"decision": "ATTENTION (vent arrière)", "reasons": reasons}

    reasons.append("Critères simplifiés satisfaits (modèle pédagogique)")
    return {"decision": "GO (pédagogique)", "reasons": reasons}


def _prompt_non_empty(prompt: str) -> str:
    while True:
        s = input(prompt).strip()
        if s:
            return s
        print("Entrée vide. Merci de réessayer.")


def _prompt_float(prompt: str, min_value: float | None = None) -> float:
    while True:
        s = input(prompt).strip().replace(",", ".")
        try:
            v = float(s)
        except ValueError:
            print("Valeur invalide. Merci d'entrer un nombre.")
            continue
        if min_value is not None and v < min_value:
            print(f"Valeur invalide. Merci d'entrer un nombre >= {min_value}.")
            continue
        return v


def _prompt_choice(prompt: str, choices: set[str]) -> str:
    choices_lower = {c.lower() for c in choices}
    while True:
        s = input(prompt).strip().lower()
        if s in choices_lower:
            return s
        print(f"Choix invalide. Valeurs possibles: {', '.join(sorted(choices_lower))}.")


def _format_wind(wind: dict[str, Any]) -> str:
    if wind.get("dir") is None:
        gust = f"G{wind['gust']}" if wind.get("gust") else ""
        return f"VRB{wind['speed']:02d}{gust}KT"

    gust = f"G{wind['gust']}" if wind.get("gust") else ""
    return f"{wind['dir']:03d}{wind['speed']:02d}{gust}KT"


def _run_scenario(
    metar: str,
    rwy: str,
    pressure_altitude_ft: float,
    oat_c: float,
    distance_available_m: float,
    surface: str,
    mass_category: str,
    safety_margin_percent: float,
) -> int:
    runway_heading = rwy_to_heading(rwy)
    wind = parse_metar_wind(metar)
    comps = wind_components(wind["dir"], float(wind["speed"]), runway_heading)

    isa_t = isa_temperature(pressure_altitude_ft)
    da_ft = density_altitude_ft(pressure_altitude_ft, oat_c)

    base_distance_m = 400.0
    takeoff = estimate_takeoff_distance_m(
        base_distance_m=base_distance_m,
        pressure_altitude_ft=pressure_altitude_ft,
        oat_c=oat_c,
        headwind_kt=float(comps["headwind"]),
        mass_category=mass_category,
        surface=surface,
        safety_margin=safety_margin_percent / 100.0,
    )

    decision = go_nogo(
        distance_available_m=distance_available_m,
        distance_majoree_m=float(takeoff["distance_majoree_m"]),
        crosswind_kt=float(comps["crosswind"]),
        headwind_kt=float(comps["headwind"]),
    )

    print()
    print("=== Assistant pédagogique décollage (non opérationnel) ===")
    print("DISCLAIMER: usage pédagogique uniquement — ne pas utiliser pour une décision réelle.")
    print()
    print(f"METAR: {metar.strip()}")
    print(f"Vent extrait: {_format_wind(wind)}")
    print(f"Piste: RWY {rwy.strip()} (cap ~ {runway_heading}°)")
    print(
        f"Composantes: headwind={comps['headwind']:.1f} kt ; crosswind={comps['crosswind']:.1f} kt"
    )
    print()
    print(f"PA: {pressure_altitude_ft:.0f} ft ; OAT: {oat_c:.1f}°C")
    print(f"ISA: {isa_t:.1f}°C ; Density Altitude (DA): {da_ft:.0f} ft (approx.)")
    print()
    print(
        "Distance décollage (modèle pédagogique): "
        f"{takeoff['distance_estimee_m']:.0f} m"
        f" ; majorée (+{safety_margin_percent:.0f}%): {takeoff['distance_majoree_m']:.0f} m"
    )
    print(
        f"Distance disponible: {distance_available_m:.0f} m ; Surface: {surface} ; Masse: {mass_category}"
    )
    print()
    print(f"Décision: {decision['decision']}")
    for reason in decision["reasons"]:
        print(f"- {reason}")
    print()
    print("Détails des corrections appliquées:")
    for line in takeoff["details_corrections"]:
        print(f"- {line}")
    print()

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="takeoff_mini-project",
        description=(
            "Assistant pédagogique (non opérationnel) pour estimer DA, vent de travers et "
            "distance de décollage (modèle simplifié)."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Exécute un scénario de démonstration (valeurs par défaut).",
    )
    args = parser.parse_args(argv)

    try:
        if args.demo:
            return _run_scenario(
                metar="LFXX 271200Z 12018G28KT 9999 SCT020 28/17 Q1013",
                rwy="09",
                pressure_altitude_ft=500.0,
                oat_c=28.0,
                distance_available_m=900.0,
                surface="hard",
                mass_category="normal",
                safety_margin_percent=30.0,
            )

        print("=== Mode interactif ===")
        print("DISCLAIMER: usage pédagogique uniquement — ne pas utiliser pour une décision réelle.")
        print()

        metar = _prompt_non_empty("METAR (ex: LFXX ... 12018G28KT ...): ")
        rwy = _prompt_non_empty("Piste (ex: 09, 27, 36): ")
        pressure_altitude_ft = _prompt_float("Pressure Altitude (PA) en ft: ", min_value=-1000.0)
        oat_c = _prompt_float("Température (OAT) en °C: ", min_value=-80.0)
        distance_available_m = _prompt_float("Longueur de piste disponible en m: ", min_value=0.0)
        surface = _prompt_choice("Surface ('hard' ou 'grass'): ", {"hard", "grass"})
        mass_category = _prompt_choice(
            "Masse ('light', 'normal', 'heavy'): ", {"light", "normal", "heavy"}
        )
        safety_margin_percent = _prompt_float("Marge de sécurité en % (ex: 30): ", min_value=0.0)

        return _run_scenario(
            metar=metar,
            rwy=rwy,
            pressure_altitude_ft=pressure_altitude_ft,
            oat_c=oat_c,
            distance_available_m=distance_available_m,
            surface=surface,
            mass_category=mass_category,
            safety_margin_percent=safety_margin_percent,
        )

    except ValueError as e:
        print(f"Erreur: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrompu par l'utilisateur.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
