"""The demonstration adventure: authored content, compiled and proved like any other.

It never claims an AI verdict. `python -m mindcrafted.generator.demo_campaign` rebuilds
the shipped package from the notes in mindcrafted/demo and plays it in a browser.
"""

import argparse
import json
from pathlib import Path
import tempfile

from .adaptive_difficulty import attach_variants
from .world import compile_world
from .world_boss import compile_boss
from .world_campaign import assemble_campaign, write_campaign
from .world_package import make_package, quality_gate

HOME = Path(__file__).resolve().parents[1] / "demo"
PACKAGE = HOME / "bosque.pkg.json"
SOURCE = (HOME / "apuntes.md").read_text(encoding="utf-8")
TITLE = "El bosque que olvidó crecer"
COURSE_ID = "demo_bosque"


def fact(start):
    """The literal line of the notes that begins with these words."""
    return next(line for line in SOURCE.splitlines() if line.startswith(start))


def passage(*starts):
    """One literal, continuous fragment covering every cited line."""
    lines = SOURCE.splitlines()
    found = [lines.index(fact(start)) for start in starts]
    return "\n".join(lines[min(found):max(found) + 1])


def rule(key, skill, description, *starts):
    return {"id": key, "skill": skill, "description": description, "evidence": passage(*starts)}


# --- Cómo se alimenta cada ser vivo ---------------------------------------------------

LIVING = {  # name: (label, property, first words of the fact, what the player reads on the card)
    "encina": ("Encina", "luz", "La encina es", "Fabrica su alimento con la luz del sol."),
    "drosera": ("Drosera", "luz", "La drosera", "Atrapa insectos, pero fabrica su alimento con luz."),
    "ciervo": ("Ciervo", "come", "El ciervo es", "Se alimenta de hojas y brotes."),
    "pulgon": ("Pulgón", "come", "El pulgón", "Vive pegado a la planta y se alimenta de su savia."),
    "moho": ("Moho", "recicla", "El moho", "Transforma hojas muertas en nutrientes."),
    "seta": ("Seta", "recicla", "La seta", "Crece del suelo como una planta, pero transforma madera muerta en nutrientes."),
    "alga": ("Alga", "luz", "El alga", "Fabrica su alimento con luz dentro del agua."),
    "helecho": ("Helecho", "luz", "El helecho", "Fabrica su alimento con la poca luz que llega al suelo."),
    "buho": ("Búho", "come", "El búho es un consumidor", "Se alimenta de ratones."),
    "coral": ("Coral", "come", "El coral", "Parece una planta, pero se alimenta de pequeños animales."),
    "bacteria": ("Bacteria del suelo", "recicla", "La bacteria", "Transforma restos muertos en nutrientes."),
    "yesquero": ("Hongo yesquero", "recicla", "El hongo yesquero", "Transforma troncos caídos en nutrientes."),
}
GROUPS = [("productores", "Productores", "luz", "Un productor fabrica su propio alimento con luz."),
          ("consumidores", "Consumidores", "come", "Un consumidor se alimenta de otros seres vivos."),
          ("descomponedores", "Descomponedores", "recicla", "Un descomponedor transforma restos muertos en nutrientes.")]


def sorting(pid, story, names, evidence=None):
    """`evidence` keeps the same supporting facts when only the amount of work changes."""
    cited = evidence or names
    return {"id": pid, "role": "challenge", **story,
            "objective": "Clasificar seres vivos por cómo obtienen su alimento",
            "knowledge": {
                "concept": "niveles tróficos",
                "learning_action": "Comparar cómo se alimenta cada ser vivo con el criterio de cada sala y llevarlo a la que cumple.",
                "requiredRules": [*(rule(gid, f"alimento.{gid}", text, *(LIVING[n][2] for n in cited if LIVING[n][1] == prop))
                                    for gid, _, prop, text in GROUPS),
                                  rule("todos", "alimento.clasificar", "Todo ser vivo tiene un lugar según cómo se alimenta.",
                                       "Los seres vivos del bosque")]},
            "mechanics": {
                "archetype": "classification_zones", "schemaVersion": 1,
                "properties": [{"id": "luz", "label": "Fabrica su alimento con luz"}, {"id": "come", "label": "Se alimenta de seres vivos"},
                               {"id": "recicla", "label": "Transforma restos muertos"}],
                "items": [{"id": n, "label": LIVING[n][0], "clue": LIVING[n][3], "properties": [LIVING[n][1]]} for n in names],
                "zones": [{"id": "sala_" + gid, "label": label} for gid, label, _, _ in GROUPS],
                "classificationRules": [{"kind": "membership", "zone": "sala_" + gid, "requires": [prop], "excludes": [], "ruleId": gid}
                                        for gid, _, prop, _ in GROUPS],
                "goals": [{"kind": "all_classified", "ruleId": "todos"}]}}


FIRST = ["encina", "drosera", "ciervo", "pulgon", "moho", "seta"]
SECOND = ["alga", "helecho", "buho", "coral", "bacteria", "yesquero"]
CAVE = ["drosera", "coral", "seta", "helecho", "pulgon", "bacteria"]
CAVE_STORY = {
    "title": "La cueva de los disfraces",
    "introduction": "Aquí abajo todo parece otra cosa. Olvida la forma y el color: pregúntate siempre de dónde saca cada uno su alimento.",
    "reflection": "Una planta que caza, un animal que parece planta y una seta que no es ninguna de las dos. Ya no te engaña el disfraz.",
    "hint": "Drosera y Helecho usan luz. Coral y Pulgón comen seres vivos. Seta y Bacteria del suelo transforman restos."}


# --- Procesos con etapas ----------------------------------------------------------------

def journey(pid, concept, story, objective, stages, order, choice, whole):
    """stages: (id, label, optional). order: (before, after, first words, reason). choice: (ids, first words, text)."""
    rules = [rule(f"{pid}_{i}", "proceso.orden", reason, start) for i, (_, _, start, reason) in enumerate(order)]
    rules += [rule(f"{pid}_camino", "proceso.elegir", choice[2], choice[1]), rule(f"{pid}_fin", "proceso.completar", "El proceso termina cuando ocurren sus etapas necesarias.", *whole)]
    return {"id": pid, "role": "challenge", **story, "objective": objective,
            "knowledge": {"concept": concept, "learning_action": "Recorrer las etapas en el orden que permiten sus dependencias y elegir una sola alternativa.", "requiredRules": rules},
            "mechanics": {"archetype": "timeline_path", "schemaVersion": 1,
                          "stages": [{"id": key, "label": label, "optional": optional, "duration": 1} for key, label, optional in stages],
                          "timelineRules": [*({"kind": "precedence", "before": a, "after": b, "ruleId": f"{pid}_{i}"} for i, (a, b, _, _) in enumerate(order)),
                                            {"kind": "one_of", "stages": list(choice[0]), "ruleId": f"{pid}_camino"}],
                          "goals": [{"kind": "complete", "stages": [key for key, _, optional in stages if not optional], "order": "strict", "ruleId": f"{pid}_fin"}]}}


def recovery():
    return journey("sendero", "sucesión ecológica", {
        "title": "El sendero quemado",
        "introduction": "Llevo treinta inviernos cruzando este claro. Desde el incendio, nadie recuerda por dónde se empieza. Pisa las piedras en orden: cada una solo despierta si ya existe lo que necesita.",
        "reflection": "¿Ves? No era una lista de memoria. Cada etapa preparó el suelo de la siguiente.",
        "hint": "Protección del suelo, siembra o plantación (solo una), primer riego, arbustos y, al final, árboles."},
        "Ordenar las etapas con las que se recupera un claro quemado",
        [("suelo", "Protección del suelo", False), ("siembra", "Siembra de semillas", True), ("brotes", "Plantación de brotes", True),
         ("riego", "Primer riego", False), ("arbustos", "Crecimiento de arbustos", False), ("arboles", "Regreso de los árboles", False)],
        [("suelo", "siembra", "La protección del suelo ocurre antes de la siembra", "Una semilla se pierde si la lluvia todavía arrastra el suelo."),
         ("suelo", "brotes", "La protección del suelo ocurre antes de la plantación", "Un brote no agarra en un suelo que se desliza."),
         ("siembra", "riego", "La siembra de semillas ocurre", "El primer riego despierta las semillas que ya están en la tierra."),
         ("brotes", "riego", "La plantación de brotes ocurre", "El primer riego asienta los brotes ya plantados."),
         ("riego", "arbustos", "El primer riego", "Los arbustos crecen cuando el agua ya ha llegado."),
         ("arbustos", "arboles", "El crecimiento de arbustos", "Los árboles vuelven a la sombra de los arbustos.")],
        (("siembra", "brotes"), "Cada claro permite", "Cada claro usa un solo método: siembra o plantación."),
        ("La recuperación del claro",))


def drought_plan():
    return journey("sequia", "plan contra la sequía", {
        "title": "El plan de la sequía",
        "introduction": "Esta noche no hay sendero marcado. Tú decides cómo llega el agua: canal o goteo. Lo que elijas aquí cambiará lo que Bruno pueda repartir después.",
        "reflection": "Elegiste un sistema y el valle responde a tu decisión. Corre con Bruno: el Manantial ya no es el mismo.",
        "hint": "Alerta, revisión del embalse, canal o goteo (solo uno), reparto del agua y medición de humedad."},
        "Ordenar el plan contra la sequía y elegir un sistema de riego",
        [("alerta", "Alerta de sequía", False), ("embalse", "Revisión del embalse", False), ("canal", "Apertura del canal", True), ("goteo", "Puesta en marcha del goteo", True),
         ("reparto", "Reparto del agua", False), ("humedad", "Medición de humedad", False)],
        [("alerta", "embalse", "La alerta de sequía", "Sin alerta, nadie va a mirar cuánta agua queda."),
         ("embalse", "canal", "La revisión del embalse ocurre antes de la apertura", "Nadie abre el canal sin saber cuánta agua hay."),
         ("embalse", "goteo", "La revisión del embalse ocurre antes de la puesta", "El goteo se ajusta al agua que queda en el embalse."),
         ("canal", "reparto", "La apertura del canal", "Por un canal cerrado no llega nada que repartir."),
         ("goteo", "reparto", "La puesta en marcha", "El goteo solo reparte después de ponerse en marcha."),
         ("reparto", "humedad", "El reparto del agua", "La humedad se mide cuando el agua ya ha tocado la tierra.")],
        (("canal", "goteo"), "Cada sequía permite", "Cada sequía permite un solo sistema: canal o goteo."),
        ("El plan contra la sequía es",))


# --- Cadenas y reparto --------------------------------------------------------------------

def chain(pid, story, hunter, preys, plant, membership):
    nodes = [(hunter[0], hunter[1], "depredador"), *((key, label, "come_plantas") for key, label in preys), (plant[0], plant[1], "planta"), ("sol", "Luz del sol", "luz")]
    h, (a, b), p = hunter[0], [key for key, _ in preys], plant[0]
    links = [(h, a), (h, b), (a, p), (b, p), (p, "sol"), (h, p), (h, "sol"), (a, "sol"), (b, "sol"), ("sol", p), (p, a)]
    return {"id": pid, "role": "challenge", **story, "objective": f"Conectar al {hunter[1].lower()} con la luz del sol siguiendo de quién depende cada ser vivo",
            "knowledge": {"concept": "dependencias en una cadena alimentaria",
                          "learning_action": "Tender enlaces dirigidos entre seres vivos según de quién dependen y comprobar que la cadena llega a la luz.",
                          "requiredRules": [
                              rule("eslabones", "cadena.dependencias", "Depredador → herbívoro → planta → luz; ningún eslabón se salta.", "En el modelo del valle", "Los herbívoros dependen", membership),
                              rule("una_presa", "cadena.presa", "En este modelo cada depredador sigue a una sola presa.", "Cada depredador utiliza"),
                              rule("llega_luz", "cadena.completa", "La cadena llega desde el depredador hasta la luz.", "Para que un depredador")]},
            "mechanics": {"archetype": "node_connect", "schemaVersion": 1,
                          "nodes": [{"id": key, "label": label, "kind": kind} for key, label, kind in nodes],
                          "edges": [{"id": f"{s}_{t}", "source": s, "target": t} for s, t in links],
                          "connectionRules": [
                              {"kind": "compatible", "ruleId": "eslabones", "allowed": [{"sourceKind": s, "targetKind": t} for s, t in
                                  [("depredador", "come_plantas"), ("come_plantas", "planta"), ("planta", "luz")]]},
                              {"kind": "degree", "node": h, "direction": "out", "min": 1, "max": 1, "ruleId": "una_presa"}],
                          "goals": [{"source": h, "target": "sol", "ruleId": "llega_luz"}]}}


def water(pid, story, loads, *facts):
    return {"id": pid, "role": "challenge", **story, "objective": "Repartir los riegos entre los depósitos sin pasar de su capacidad ni mezclar el agua",
            "knowledge": {"concept": "reparto de un recurso limitado", "learning_action": "Asignar cada riego a un depósito sumando su consumo y respetando el tipo de agua que necesita.",
                          "requiredRules": [
                              rule("filtrada", "agua.calidad", "Los brotes necesitan agua filtrada; los árboles adultos aceptan cualquiera.", "Los riegos de brotes", "Laguna es"),
                              rule("capacidad", "agua.capacidad", "Lo que sale de un depósito no puede pasar de su capacidad.", "La carga total", *facts),
                              rule("todos_regados", "agua.reparto", "Ningún cultivo se queda sin agua.", "El valle requiere")]},
            "mechanics": {"archetype": "resource_balance", "schemaVersion": 1,
                          "loads": [{"id": key, "label": label, "kind": kind, "amount": amount} for key, label, kind, amount in loads],
                          "targets": [{"id": "laguna", "label": "Laguna", "kind": "sin_filtrar"}, {"id": "manantial", "label": "Manantial", "kind": "filtrada"},
                                      {"id": "aljibe", "label": "Aljibe", "kind": "filtrada"}],
                          "allocationRules": [
                              {"kind": "compatible", "ruleId": "filtrada", "allowed": [{"sourceKind": s, "targetKind": t} for s, t in
                                  [("brote", "filtrada"), ("adulto", "sin_filtrar"), ("adulto", "filtrada")]]},
                              {"kind": "capacity", "ruleId": "capacidad", "limits": [{"target": t, "min": 0, "max": 4} for t in ("laguna", "manantial", "aljibe")]}],
                          "goals": [{"kind": "all_assigned", "ruleId": "todos_regados"}]}}


# --- La aventura ---------------------------------------------------------------------------

def clearing():
    return {"title": "El claro quemado", "introduction": "El verano pasado ardió el valle. Las raíces siguen vivas, pero el bosque olvidó cómo se crece. Tú traes los apuntes que él perdió.",
            "puzzles": [sorting("fichas", {
                "title": "Las fichas de Nilo",
                "introduction": "¡Ah, por fin alguien! Soy Nilo, guardo el archivo del valle. El humo mezcló mis fichas y yo ya no distingo quién alimenta a quién. Toma cada una, lee cómo se alimenta y llévala a su sala. Ojo con la Drosera: engaña a todo el mundo.",
                "reflection": "La Drosera caza insectos y aun así vive de la luz. Me la has clasificado mejor que yo. El claro empieza a respirar.",
                "hint": "Encina y Drosera usan luz. Ciervo y Pulgón comen seres vivos. Moho y Seta transforman restos."}, FIRST), recovery()]}


def keepers_house():
    return {"title": "La casa del guardabosques", "introduction": "Mapas, frascos y tres guardianes que no se ponen de acuerdo. En esta casa se decidía a quién cuidar primero.",
            "puzzles": [chain("cadena", {
                "title": "El mapa de Iris",
                "introduction": "No toques eso. Bueno, sí, tócalo. Soy Iris. Este mapa mostraba de quién depende cada animal y alguien arrancó los hilos. Empieza en quien depende, camina hasta aquello que necesita y ata el hilo. Si el Zorro no llega a la luz, no come nadie.",
                "reflection": "Del zorro a la luz sin saltarte a nadie. Cuando falte la hierba, ya sabes quién lo notará primero… y quién después.",
                "hint": "Zorro → Conejo → Hierba → Luz del sol. El Ciervo también sirve en lugar del Conejo, pero solo uno."},
                ("zorro", "Zorro"), (("conejo", "Conejo"), ("ciervo_n", "Ciervo")), ("hierba", "Hierba"), "El zorro es"),
                sorting("vitrina", {
                    "title": "La vitrina rota",
                    "introduction": "Volvemos a vernos. Esta vitrina guardaba lo que no se ve a simple vista. Uno de estos seres parece planta y no lo es. No te diré cuál.",
                    "reflection": "Era el Coral, claro. Un animal que se disfraza de jardín. Guardaré esta vitrina con tu nombre.",
                    "hint": "Alga y Helecho usan luz. Búho y Coral comen seres vivos. Bacteria del suelo y Hongo yesquero transforman restos."}, SECOND),
                water("aljibes", {
                    "title": "Los depósitos de Bruno",
                    "introduction": "Bruno, encantado, no tengo tiempo. Tres depósitos, cuatro riegos y todos quieren el mismo grifo. Suma antes de abrir: si pides más de cuatro a un depósito, revienta. Y a los brotes no me les des agua de la Laguna.",
                    "reflection": "Ni una gota de más. Yo llevaba una semana moviendo tuberías a gritos y tú lo has resuelto sumando.",
                    "hint": "Vivero y Semillero van uno al Manantial y otro al Aljibe. Robledal y Pinar caben juntos en la Laguna."},
                    [("vivero", "Vivero", "brote", 3), ("semillero", "Semillero", "brote", 3), ("robledal", "Robledal", "adulto", 2), ("pinar", "Pinar", "adulto", 2)],
                    "Vivero y Semillero")]}


def cave(amount):
    return {"title": "La cueva de los disfraces", "introduction": "Bajo la casa hay una cueva húmeda. Lo que crece aquí se adapta a quien entra.",
            "puzzles": [sorting("disfraces", CAVE_STORY, CAVE[:amount], evidence=CAVE)]}


def drought_night():
    phases = [drought_plan(), water("reserva", {
        "title": "La última reserva",
        "introduction": "Con el sistema que elegiste, el Manantial da lo que da: mira su medidor. Quedan cuatro cultivos y media noche. Reparte bien y el bosque amanece.",
        "reflection": "Aguanta… aguanta… ¡aguanta! Nadie se queda seco. Ahora falta lo más difícil: que todo vuelva a depender de todo.",
        "hint": "Orquídeas en el Manantial, Musgos y Helechos en el Aljibe y Encinar en la Laguna."},
        [("orquideas", "Orquídeas", "brote", 3), ("musgos", "Musgos", "brote", 2), ("helechos", "Helechos", "brote", 2), ("encinar", "Encinar", "adulto", 3)],
        "Orquídeas consume"),
        chain("amanecer", {
            "title": "El primer búho",
            "introduction": "Escucha. ¿No lo oyes? Todavía no ha vuelto. El Búho no regresará a un bosque donde su cadena esté rota. Átala entera, hasta la luz.",
            "reflection": "Ahí está. Ha vuelto. Un bosque no crece porque alguien se lo ordene: crece cuando cada uno encuentra aquello de lo que depende.",
            "hint": "Búho → Ratón → Encina → Luz del sol. La Ardilla puede ocupar el lugar del Ratón, pero solo una de las dos."},
            ("buho_n", "Búho"), (("raton", "Ratón"), ("ardilla", "Ardilla")), ("encina_n", "Encina"), "El búho es un depredador")]
    transfer = fact("El canal abierto")
    bindings = [[], [{"variable": "manantial_max", "kind": "resource_capacity", "ruleId": "capacidad", "targetId": "manantial", "evidence": transfer}], []]
    exports = [[{"variable": "manantial_max", "kind": "stage_visited", "controlId": "canal", "ruleId": "sequia_camino", "evidence": transfer,
                 "cases": [{"when": True, "value": 4}, {"when": False, "value": 5}]}], [], []]
    return {"schemaVersion": 1, "id": "noche_sequia", "title": "La noche de la sequía",
            "introduction": "La sequía llega de golpe y los guardianes de piedra despiertan con sed. Lo que decidas al principio cambiará lo que puedas hacer después.",
            "requiredSkills": sorted({r["skill"] for p in phases for r in p["knowledge"]["requiredRules"]}),
            "requiredConcepts": [p["knowledge"]["concept"] for p in phases],
            "sharedState": [{"id": "manantial_max", "label": "Capacidad del Manantial", "values": [4, 5]}],
            "phases": [{"id": f"fase_{i + 1}", "next": f"fase_{i + 2}" if i < 2 else None, "puzzle": p, "bindings": bindings[i], "exports": exports[i]} for i, p in enumerate(phases)],
            "failurePolicy": "retry_current", "hintPolicy": "current_phase",
            "completion": {"flag": "bosque_despierto", "xpBonus": 100, "description": "Llueve sobre el valle y el bosque recuerda cómo crecer."}}


def worlds():
    """Every region of the adventure in play order, plus the cave's three difficulties."""
    first, second = compile_world(clearing(), SOURCE), compile_world(keepers_house(), SOURCE)
    levels = {level: compile_world(cave(amount), SOURCE, difficulty=difficulty)
              for level, amount, difficulty in (("EASY", 3, "study"), ("NORMAL", 4, "normal"), ("HARD", 6, "hard"))}
    taught = sorted({r["skill"] for w in (first, second) for p in w["puzzles"] for r in p["knowledge"]["requiredRules"]})
    return [first, second, levels["NORMAL"], compile_boss(drought_night(), SOURCE, prior_skills=taught)], levels


def build(output_dir, *, screenshot=None, progress=print):
    regions, levels = worlds()
    packages = []
    for world, chunk in zip(regions, ("claro", "casa", "cueva", "sequia")):
        progress(f"Comprobando {world['title']}")
        package = make_package(world, SOURCE, chunk)
        package.update(developmentDemo=True, authorship={"mode": "authored", "aiJudge": "not_run"})
        package["quality"] = quality_gate(world, SOURCE)
        if package["quality"]["errors"]:
            raise ValueError(f"{world['title']}: " + "; ".join(package["quality"]["errors"]))
        packages.append(package)
    campaign = assemble_campaign(packages, COURSE_ID, TITLE, development=True)
    campaign["authorship"] = {"mode": "authored", "aiJudge": "not_run"}
    progress("Comprobando las tres dificultades de la cueva")
    campaign = attach_variants(campaign, 2, levels, SOURCE)
    progress("Jugando la aventura completa")
    write_campaign(campaign, output_dir, screenshot=screenshot, sources=[SOURCE] * len(packages))
    return json.loads((Path(output_dir) / "game.pkg.json").read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Carpeta para la página portátil y las capturas")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as scratch:
        output = args.output or Path(scratch)
        output.mkdir(parents=True, exist_ok=True)
        package = build(output, screenshot=output / "bosque.png")
    PACKAGE.write_text(json.dumps(package, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    print(f"Aventura comprobada: {PACKAGE} ({PACKAGE.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
