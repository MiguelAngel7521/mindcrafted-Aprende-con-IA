"""Authored offline fixture: walk the photosynthesis chain from light to sugar."""

SOURCE = """La fotosíntesis es un proceso con etapas encadenadas.
La captación de luz ocurre antes de la ruptura del agua.
La ruptura del agua da paso a la formación de ATP.
La formación de ATP ocurre antes de la fijación del carbono.
La fijación del carbono da paso a la producción de glucosa.
"""


def blueprint():
    lines = SOURCE.splitlines()
    stages = [("luz", "Captación de luz"), ("agua", "Ruptura del agua"), ("atp", "Formación de ATP"),
              ("carbono", "Fijación del carbono"), ("glucosa", "Producción de glucosa")]
    descriptions = ["Sin luz captada no se puede romper el agua.", "La ruptura del agua hace posible formar ATP.",
                    "Fijar carbono consume el ATP formado antes.", "La glucosa se produce con el carbono ya fijado."]
    pairs = list(zip(stages, stages[1:]))
    return {
        "title": "El invernadero dormido",
        "introduction": "El invernadero perdió su ritmo. Las plantas esperan que alguien recorra el proceso en orden.",
        "puzzles": [{
            "id": "sendero_fotosintesis", "title": "El sendero de la luz",
            "objective": "Ordenar las etapas de la fotosíntesis por dependencia",
            "introduction": "Cada baliza despierta una etapa. Si recorres una antes de que exista lo que necesita, la energía "
                            "se pierde. Piensa qué hace posible a cada una antes de caminar.",
            "reflection": "No memorizaste una lista: cada etapa fabricó algo que la siguiente necesitaba.",
            "hint": "Luz, agua, ATP, carbono y, al final, glucosa.",
            "role": "challenge",
            "knowledge": {"concept": "etapas de la fotosíntesis", "learning_action": "Recorrer las etapas físicamente en el orden que permiten sus dependencias.", "requiredRules": [
                *({"id": f"paso_{i}", "skill": f"etapa_{after[0]}", "description": descriptions[i], "evidence": lines[i + 1]}
                  for i, (_, after) in enumerate(pairs)),
                {"id": "proceso_completo", "skill": "secuencia_fotosintesis",
                 "description": "El proceso termina cuando ocurren todas sus etapas.",
                 "evidence": lines[0] + "\n" + lines[1]}]},
            "mechanics": {
                "archetype": "timeline_path", "schemaVersion": 1,
                "stages": [{"id": key, "label": label, "optional": False, "duration": 1} for key, label in stages],
                "timelineRules": [{"kind": "precedence", "before": before[0], "after": after[0], "ruleId": f"paso_{i}"}
                                  for i, (before, after) in enumerate(pairs)],
                "goals": [{"kind": "complete", "stages": [key for key, _ in stages], "order": "strict",
                           "ruleId": "proceso_completo"}]}}]}
