"""Authored offline fixture: classify living beings by stated, observable criteria."""

SOURCE = """Los vertebrados se organizan según características que podemos observar.
La ballena es un mamífero porque amamanta a sus crías y respira con pulmones.
El murciélago es un mamífero porque tiene pelo y amamanta a sus crías.
El pingüino es un ave porque está cubierto de plumas y pone huevos de cáscara dura.
El avestruz es un ave porque está cubierto de plumas aunque no pueda volar.
La tortuga es un reptil porque tiene escamas y respira con pulmones.
La serpiente es un reptil porque su piel está cubierta de escamas secas.
"""


def blueprint():
    lines = [line for line in SOURCE.splitlines() if " es un" in line]
    return {
        "title": "El archivo de la naturaleza",
        "introduction": "Una tormenta mezcló las fichas del archivo. Sin orden, las salas siguen a oscuras.",
        "puzzles": [{
            "id": "archivo_vertebrados", "title": "El archivo mezclado",
            "objective": "Clasificar vertebrados por sus características observables",
            "introduction": "Alguien guardaba estos animales por su aspecto y todo se desordenó. Recoge cada ficha, lee qué "
                            "característica describe y llévala a la sala que la exige. El nombre puede engañarte.",
            "reflection": "La ballena vive en el agua y el murciélago vuela, pero ambos amamantan a sus crías. "
                          "Una clasificación útil mira características, no apariencias.",
            "hint": "Las crías que maman leche van con los mamíferos, las plumas con las aves y las escamas con los reptiles.",
            "role": "challenge",
            "knowledge": {"concept": "clasificación de vertebrados", "learning_action": "Comparar la característica de cada animal con el criterio de cada sala y transportarlo a la que cumple.", "requiredRules": [
                {"id": "mamiferos", "skill": "criterio_mamiferos", "description": "Un mamífero amamanta a sus crías.",
                 "evidence": "\n".join(lines[0:2])},
                {"id": "aves", "skill": "criterio_aves", "description": "Un ave está cubierta de plumas.",
                 "evidence": "\n".join(lines[2:4])},
                {"id": "reptiles", "skill": "criterio_reptiles", "description": "Un reptil tiene la piel con escamas.",
                 "evidence": "\n".join(lines[4:6])},
                {"id": "archivo_completo", "skill": "clasificar_por_criterio",
                 "description": "Todos los vertebrados del archivo necesitan un grupo.",
                 "evidence": "Los vertebrados se organizan según características que podemos observar.\n" + lines[0]}]},
            "mechanics": {
                "archetype": "classification_zones", "schemaVersion": 1,
                "properties": [{"id": "leche", "label": "Amamanta a sus crías"}, {"id": "plumas", "label": "Tiene plumas"},
                               {"id": "escamas", "label": "Tiene escamas"}, {"id": "pulmones", "label": "Respira con pulmones"}],
                "items": [
                    {"id": "ballena", "label": "Ballena", "clue": "Amamanta a sus crías y respira con pulmones.", "properties": ["leche", "pulmones"]},
                    {"id": "murcielago", "label": "Murciélago", "clue": "Tiene pelo y amamanta a sus crías.", "properties": ["leche"]},
                    {"id": "pinguino", "label": "Pingüino", "clue": "Está cubierto de plumas y pone huevos de cáscara dura.", "properties": ["plumas"]},
                    {"id": "avestruz", "label": "Avestruz", "clue": "Está cubierto de plumas aunque no pueda volar.", "properties": ["plumas"]},
                    {"id": "tortuga", "label": "Tortuga", "clue": "Tiene escamas y respira con pulmones.", "properties": ["escamas", "pulmones"]},
                    {"id": "serpiente", "label": "Serpiente", "clue": "Su piel está cubierta de escamas secas.", "properties": ["escamas"]}],
                "zones": [{"id": "sala_mamiferos", "label": "Mamíferos"}, {"id": "sala_aves", "label": "Aves"},
                          {"id": "sala_reptiles", "label": "Reptiles"}],
                "classificationRules": [
                    {"kind": "membership", "zone": "sala_mamiferos", "requires": ["leche"], "excludes": [], "ruleId": "mamiferos"},
                    {"kind": "membership", "zone": "sala_aves", "requires": ["plumas"], "excludes": [], "ruleId": "aves"},
                    {"kind": "membership", "zone": "sala_reptiles", "requires": ["escamas"], "excludes": [], "ruleId": "reptiles"}],
                "goals": [{"kind": "all_classified", "ruleId": "archivo_completo"}]}}]}
