"""Recurring characters. Identity is authored fiction; it never states academic facts."""

CAST = {
    "node_connect": {"name": "Iris", "role": "engineer", "personality": "Tiende cables mientras piensa en voz alta."},
    "resource_balance": {"name": "Bruno", "role": "operator", "personality": "Práctico; no soporta ver un medidor en rojo."},
    "machine_configuration": {"name": "Vega", "role": "engineer", "personality": "Meticulosa; prueba todo dos veces."},
    "classification_zones": {"name": "Nilo", "role": "researcher", "personality": "Archivista paciente; colecciona rarezas."},
    "timeline_path": {"name": "Alma", "role": "guide", "personality": "Guía de caminos; recuerda cada paso."},
}
DEFAULT = {"name": "Luna", "role": "mentor", "personality": "Mentora de la expedición."}


def character(archetype):
    return CAST.get(archetype, DEFAULT)


def profiles(world):
    """Deterministic NPC profiles for packages without an AI campaign plan."""
    return {p["id"]: {"role": character(p["archetype"])["role"], "mode": "CONTEXTUAL",
                      "narrativePurpose": character(p["archetype"])["personality"]} for p in world["puzzles"]}
