"""A complete campaign from the student's own material, without any AI provider.

Used when no provider is configured or when one fails. The structure comes from
source_puzzles; the fiction below is authored and never states academic facts.
Packages are marked as not reviewed by an AI judge and are never presented as such.
"""
from pathlib import Path
import hashlib

from .knowledge_features import MAX_SOURCE_CHARS
from .source_puzzles import design, opportunities, quoted
from .world import compile_world, validate_world
from .world_boss import compile_boss
from .world_campaign import assemble_campaign, write_campaign
from .world_package import make_package, quality_gate, runtime_probe

MAX_REGIONS, MAX_PUZZLES = 6, 3
STORIES = {
    "classification_zones": [
        {"title": "El archivo revuelto",
         "introduction": "Un temblor mezcló todas las fichas del archivo. Recoge una, lee qué cuenta y llévala a la sala que le corresponde. Fíjate en lo que es, no en cómo suena su nombre.",
         "reflection": "Mira: cada sala volvió a encenderse. No ordenaste nombres, sino las razones por las que cada caso pertenece a su grupo."},
        {"title": "La colección perdida",
         "introduction": "El guardián anterior guardó la colección a toda prisa y nada está en su sitio. Devuelve cada ficha a su sala y las puertas volverán a reconocerte.",
         "reflection": "La colección tiene sentido otra vez. Si mañana llega un caso nuevo, ya sabes qué preguntarte antes de guardarlo."},
        {"title": "Las salas en penumbra",
         "introduction": "Estas salas solo se iluminan cuando guardan lo que deben. Lleva cada ficha a su lugar; si dudas, vuelve a leerla con calma.",
         "reflection": "Luz en todas las salas. Comparar antes de decidir te ahorró muchos paseos."}],
    "timeline_path": [
        {"title": "El sendero desordenado",
         "introduction": "Las balizas de este sendero cuentan un proceso, pero el viento cambió su lugar. Camina por ellas en el orden en que cada paso hace posible el siguiente.",
         "reflection": "El sendero brilla entero. Cada paso preparó el que venía después; por eso no podían cambiarse de sitio."},
        {"title": "Los pasos del guía",
         "introduction": "Un guía recorría este camino siempre igual, y no por costumbre: cada parada necesitaba la anterior. ¿Puedes repetir su recorrido?",
         "reflection": "Así caminaba él. Cuando olvides el orden, pregúntate qué necesita cada paso para empezar."},
        {"title": "El reloj de piedra",
         "introduction": "El reloj se detuvo porque sus etapas se activaron fuera de orden. Actívalas tú, una tras otra, y volverá a marcar el ritmo.",
         "reflection": "¡Vuelve a latir! Un proceso no es una lista suelta: es una cadena."}],
    "node_connect": [
        {"title": "La red silenciosa",
         "introduction": "Los cables se soltaron y nada se comunica. Elige un origen, camina hasta su destino y únelos. Ojo: la dirección del cable también importa.",
         "reflection": "Ya circula la energía. Cada cable que tendiste dice algo que ahora puedes explicar con tus palabras."},
        {"title": "El puente de cables",
         "introduction": "Este puente se sostiene con relaciones, no con tornillos. Une cada pieza solo con aquello que de verdad le corresponde.",
         "reflection": "Aguanta firme. Un cable de más lo habría desequilibrado tanto como uno de menos."},
        {"title": "La sala de enlaces",
         "introduction": "Alguien conectó todo con todo y la sala se bloqueó. Empieza de nuevo: pocas conexiones, pero ciertas.",
         "reflection": "Funciona. Lo importante no era tener muchos cables, sino saber por qué está cada uno."}]}
ACTIONS = {"classification_zones": "Leer cada ficha, compararla con el criterio de cada sala y transportarla a la que cumple.",
           "timeline_path": "Recorrer físicamente las etapas en el orden que permiten sus dependencias.",
           "node_connect": "Tender conexiones dirigidas entre conceptos según lo que afirma el material."}
PLACES = ("El valle dormido", "Los talleres en silencio", "La costa sin luz", "Las ruinas de piedra", "El bosque de niebla", "La cumbre helada")


def pick(options, key):
    return options[int(hashlib.sha256(key.encode()).hexdigest(), 16) % len(options)]


def answer(puzzle):
    """The last hint: a nearly complete, checkable direction."""
    m = puzzle["mechanics"]
    if m["archetype"] == "classification_zones":
        homes = {r["requires"][0]: z["label"] for z in m["zones"] for r in m["classificationRules"] if r["zone"] == z["id"]}
        return "Casi todo encaja así: " + "; ".join(f"{i['label']} → {homes[i['properties'][0]]}" for i in m["items"][:-1]) + "."
    if m["archetype"] == "timeline_path":
        labels = {s["id"]: s["label"] for s in m["stages"]}
        return "El recorrido es: " + " → ".join(labels[s] for s in m["goals"][0]["stages"]) + "."
    labels = {n["id"]: n["label"] for n in m["nodes"]}
    return "Une " + "; ".join(f"{labels[g['source']]} → {labels[g['target']]}" for g in m["goals"]) + "."


def puzzle_for(source, graph, opportunity, key, *, turn=0, suffix=""):
    story = dict(pick(STORIES[opportunity.archetype], key), hint="Pendiente", action=ACTIONS[opportunity.archetype])
    puzzle = design(source, graph, opportunity, story, turn=turn, suffix=suffix)
    puzzle["hint"] = answer(puzzle)
    return puzzle


def plan(lessons):
    """Per playable lesson: its source, structure and the objectives it can support."""
    regions = []
    for number, lesson in enumerate(lessons):
        if len(lesson["content"]) > MAX_SOURCE_CHARS:
            continue
        graph, found = opportunities(lesson["content"], f"tema{number + 1}")
        if found:
            regions.append({"lesson": lesson, "source": lesson["content"], "graph": graph, "found": found[:MAX_PUZZLES]})
    return regions[:MAX_REGIONS]


def finale(regions, title):
    """Distinct mechanics over taught skills, or None when the material cannot carry a boss."""
    chosen = {}
    for region in reversed(regions):
        for opportunity in region["found"]:
            if opportunity.depth >= 6:
                chosen.setdefault(opportunity.archetype, (region, opportunity))
    if len(chosen) < 2:
        return None
    phases, source = [], ""
    for region, opportunity in chosen.values():
        if region["source"] not in source:
            source += ("\n\n" if source else "") + region["source"]
        phases.append(puzzle_for(region["source"], region["graph"], opportunity, title + opportunity.id + "final", turn=1, suffix="_final"))
    if len(source) > MAX_SOURCE_CHARS:
        return None
    skills = list(dict.fromkeys(r["skill"] for p in phases for r in p["knowledge"]["requiredRules"]))
    if len(skills) > 24:
        return None
    concepts = [p["knowledge"]["concept"] for p in phases]
    return {"schemaVersion": 1, "id": "gran_prueba", "title": "La noche de la gran prueba",
            "introduction": "Todo lo que reparaste vuelve a fallar a la vez. Esta vez nadie te dirá qué usar: ya lo sabes.",
            "requiredSkills": skills, "requiredConcepts": concepts, "sharedState": [],
            "phases": [{"id": f"fase_{i + 1}", "next": f"fase_{i + 2}" if i + 1 < len(phases) else None, "bindings": [], "exports": [], "puzzle": p}
                       for i, p in enumerate(phases)],
            "failurePolicy": "retry_current", "hintPolicy": "current_phase",
            "completion": {"flag": "gran_prueba_superada", "xpBonus": 100, "description": "El territorio entero vuelve a la vida."}}, source


def build_packages(lessons, title, *, difficulty="normal"):
    """[(package, source)] in play order; the encounter, when possible, comes last."""
    regions = plan(lessons)
    if not regions:
        raise ValueError("MATERIAL_WITHOUT_STRUCTURE")
    packages, taught = [], []
    for number, region in enumerate(regions):
        name = region["lesson"]["title"]
        puzzles = [puzzle_for(region["source"], region["graph"], o, name + o.id) for o in region["found"]]
        used = set()
        for puzzle in puzzles:  # Two puzzles of one kind in a region still tell different stories.
            if puzzle["title"] in used:
                story = next(s for s in STORIES[puzzle["mechanics"]["archetype"]] if s["title"] not in used)
                puzzle.update({k: story[k] for k in ("title", "introduction", "reflection")})
            used.add(puzzle["title"])
        world = compile_world({"title": f"{PLACES[number % len(PLACES)]} · {name}"[:200],
                               "introduction": f"Este lugar guardaba lo que sabemos sobre {quoted([name])}. Ahora está apagado. Habla con quien encuentres y ayúdale a repararlo.",
                               "puzzles": puzzles}, region["source"], difficulty=difficulty if all(o.depth >= 6 for o in region["found"]) or difficulty != "hard" else "normal",
                              prior_skills=taught[-24:])
        packages.append((package(world, region["source"], region["lesson"]["id"]), region["source"]))
        taught += [s for s in dict.fromkeys(r["skill"] for p in puzzles for r in p["knowledge"]["requiredRules"]) if s not in taught]
    encounter = finale(regions, title)
    if encounter:
        blueprint, source = encounter
        needed = blueprint["requiredSkills"]
        prior = needed + [s for s in taught if s not in needed][:24 - len(needed)]
        packages.append((package(compile_boss(blueprint, source, prior_skills=prior), source, "gran_prueba"), source))
    return packages


def package(world, source, chunk_id):
    result = make_package(world, source, chunk_id)
    # Same meaning as every offline export: deterministic gates only, no AI verdict.
    result["developmentDemo"] = True
    result["authorship"] = {"mode": "deterministic", "aiJudge": "not_run"}
    return result


def build_campaign(lessons, course_id, title, output_dir, *, difficulty="normal", progress=lambda message: None, screenshot=None):
    """Compile, prove, play in a browser and write one campaign. Returns its manifest."""
    progress("Buscando relaciones en tus apuntes")
    packages = build_packages(lessons, title, difficulty=difficulty)
    for index, (item, source) in enumerate(packages):
        progress(f"Comprobando el lugar {index + 1} de {len(packages)}: {item['world']['title']}")
        report = quality_gate(item["world"], source, run_probes=False)
        walkthrough = validate_world(item["world"], source)["walkthrough"]
        report["runtime"] = runtime_probe(item["world"], walkthrough)
        report["checks"]["runtime"] = report["runtime"]["ok"] is True
        item["quality"] = report
    campaign = assemble_campaign([item for item, _ in packages], course_id, title, development=True)
    campaign["authorship"] = {"mode": "deterministic", "aiJudge": "not_run"}
    progress("Jugando la aventura completa para asegurarnos de que se puede terminar")
    manifest = write_campaign(campaign, Path(output_dir), screenshot=screenshot, sources=[source for _, source in packages])
    return manifest, campaign

