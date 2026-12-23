"""What a document supports, in words a student can check before playing."""
import hashlib
import re

from .archetypes import NAMES
from .knowledge_features import MAX_SOURCE_CHARS, normalized, term
from .source_puzzles import capital, opportunities, usable

DEFINITION = re.compile(
    r"^(?P<term>[^,:]{2,60}?)\s+(?:se\s+defin(?:e|en)\s+como|consisten?\s+en|significan?|se\s+refieren?\s+a|es|son|is\s+defined\s+as|refers?\s+to|means?|is|are)\s+(?P<text>\S.{12,})$", re.I)
KIND = {"membership": "grupo", "order": "orden"}
CHALLENGES = {
    "classification_zones": ("Clasificar objetos", "Recoges fichas y las llevas a la sala que cumple cada criterio."),
    "timeline_path": ("Recorrer un proceso", "Caminas por las etapas en el orden en que dependen unas de otras."),
    "node_connect": ("Conectar relaciones", "Unes con cables lo que tus apuntes dicen que está relacionado."),
    "resource_balance": ("Repartir recursos", "Distribuyes cargas sin superar capacidades."),
    "machine_configuration": ("Configurar una máquina", "Combinas piezas y ajustes que dependen entre sí.")}
COMPETENCE = {"classification_zones": "Comparar y clasificar con un criterio", "timeline_path": "Explicar un proceso por sus dependencias",
              "node_connect": "Relacionar conceptos entre sí"}


def page_of(markdown, page_map, quote):
    """The PDF page where a fragment starts, only when the fragment can be found again."""
    if not markdown or not page_map:
        return None
    first = quote.split("\n", 1)[0].strip()[:80]
    position = markdown.find(first)
    if position < 0:
        return None
    return next((page for offset, page in reversed(page_map) if offset <= position), None)


def definitions(source):
    found = {}
    for match in re.finditer(r"[^\n.;]+", source):
        quote = match.group().strip(" •\t\r")
        stated = DEFINITION.match(quote)
        if stated and not quote.endswith(":") and usable(term(stated["term"]), 5) and not re.search(r"\b(?:porque|because|antes|después|before|after)\b", stated["text"], re.I):
            found.setdefault(normalized(term(stated["term"])), {
                "term": capital(term(stated["term"])), "text": quote,
                "start": match.start() + match.group().index(quote), "end": match.start() + match.group().index(quote) + len(quote)})
    return list(found.values())


def complexity(opportunity):
    return "inicial" if opportunity.depth <= 5 else "media" if opportunity.depth <= 9 else "alta"


def analyze(lessons, *, name="Apuntes", markdown="", page_map=(), pages_without_text=(), truncated=False, has_ai=False):
    """Review of the whole document. Each entry points to the exact words it came from."""
    review = {"format": "mindcrafted-source-review", "version": 1, "source": {"name": name, "lessons": []},
              "concepts": [], "definitions": [], "relations": [], "objectives": [], "limitations": []}
    seen, taught = set(), []
    for number, lesson in enumerate(lessons):
        source = lesson["content"]
        digest = hashlib.sha256(source.encode()).hexdigest()
        entry = {"id": lesson["id"], "title": lesson["title"], "characters": len(source), "sha256": digest, "playable": False}
        review["source"]["lessons"].append(entry)
        if len(source) > MAX_SOURCE_CHARS:
            review["limitations"].append(f"«{lesson['title']}» es demasiado larga. Divídela en secciones más cortas con «## Título».")
            continue

        def ref(start, end):
            quote = source[start:end]
            return {"lesson": lesson["title"], "lessonId": lesson["id"], "sourceHash": digest, "start": start, "end": end,
                    "quote": quote, "page": page_of(markdown, page_map, quote)}

        graph, found = opportunities(source, f"tema{number + 1}")
        for item in definitions(source):
            review["definitions"].append({"term": item["term"], "text": item["text"], "ref": ref(item["start"], item["end"])})
        by_id = {}
        for relation in graph["relations"]:
            where = ref(relation["evidence"]["start"], relation["evidence"]["end"])
            by_id[relation["id"]] = where
            kind = next((label for key, label in KIND.items() if key in relation), "vínculo")
            review["relations"].append({"id": relation["id"], "kind": kind, "text": " ".join(where["quote"].split()), "ref": where})
        known = {normalized(d["term"]): d["text"] for d in review["definitions"]}
        for index, opportunity in enumerate(found):
            evidence = [by_id[i] for i in opportunity.relation_ids]
            for label in opportunity.concepts:
                key = normalized(label)
                if key not in seen:
                    seen.add(key)
                    where = next((e for e in evidence if key in normalized(e["quote"])), evidence[0])
                    review["concepts"].append({"label": label, "definition": known.get(key), "ref": where})
            title, action = CHALLENGES[opportunity.archetype]
            review["objectives"].append({
                "id": opportunity.id, "lessonId": lesson["id"], "text": opportunity.objective, "competence": COMPETENCE[opportunity.archetype],
                "complexity": complexity(opportunity), "concepts": opportunity.concepts, "prerequisites": taught[-1:] if index or number else [],
                "challenge": {"archetype": opportunity.archetype, "title": title, "action": action}, "evidence": evidence})
            taught.append(opportunity.id)
        entry["playable"] = bool(found)
        if not found:
            review["limitations"].append(
                f"«{lesson['title']}» no describe grupos, pasos ni relaciones que se puedan jugar" + (". El asistente de IA puede intentarlo." if has_ai else "; no aparecerá en la aventura."))
    if pages_without_text:
        listed = ", ".join(map(str, pages_without_text[:12])) + ("…" if len(pages_without_text) > 12 else "")
        review["limitations"].append(f"No se pudo leer texto en {'la página' if len(pages_without_text) == 1 else 'las páginas'} {listed}. Si son imágenes escaneadas, aplícales OCR.")
    if truncated:
        review["limitations"].append("El documento era muy largo y solo se leyó la primera parte.")
    if not has_ai and review["objectives"]:
        review["limitations"].append("Los retos de repartir recursos o configurar máquinas necesitan un asistente de IA configurado.")
    playable = [e for e in review["source"]["lessons"] if e["playable"]]
    review["adventure"] = {"possible": bool(playable), "regions": len(playable), "challenges": len(review["objectives"]),
                           "mechanics": [n for n in NAMES if any(o["challenge"]["archetype"] == n for o in review["objectives"])]}
    if not playable:
        review["limitations"].append(
            "Para crear una aventura necesitamos al menos dos grupos con ejemplos («La ballena es un mamífero porque…»), "
            "un proceso de cuatro pasos («La lluvia ocurre antes de la siembra») o varias dependencias («La planta necesita agua»).")
    return review
