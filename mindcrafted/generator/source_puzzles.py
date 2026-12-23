"""Deterministic puzzle designs taken only from relations the source states.

No model takes part. The solver, compiler and gates that check AI designs also
check these; a lesson without enough structure yields nothing instead of filler.
"""
from dataclasses import dataclass, field
import hashlib
import re

from .knowledge_features import BECAUSE, LIST_SEPARATOR, build_structure_graph, label_key, term

MAX_EVIDENCE = 2000
MAX_ITEMS, MAX_ZONES, MAX_STAGES = 6, 4, 6
MIN_STAGES = 4
FAMILIES = (
    ("need", re.compile(r"depend|requiere|require|necesita|need", re.I), "necesita"),
    ("make", re.compile(r"produce|permite|allow|consume|impulsa", re.I), "da lugar a"),
    ("link", re.compile(r"conecta|connect|relacion|recibe|receive|utiliza|use|contiene|contain|incluye|include|extrae|extract|→|->", re.I), "se une con"))
TAIL = re.compile(r"\s+(?:para|porque|cuando|mientras|mediante|durante|si|que|cuyo|cuya|donde|sin|al|to|because|when|while|which|that|during|if|without)\b", re.I)
WEAK_LABEL = re.compile(r"^(?:esto|esta|este|estos|estas|eso|ello|ellos|ellas|él|ella|no|si|cuando|que|también|además|it|they|this|these|that|there)\b", re.I)


@dataclass
class Opportunity:
    """One learning objective that the material supports, with every fact it relies on."""
    id: str
    archetype: str
    concept: str
    objective: str
    concepts: list[str]
    relation_ids: list[str]
    facts: list[dict] = field(repr=False)
    depth: int = 0


def capital(text):
    return text[:1].upper() + text[1:]


def usable(label, words=6, size=42):
    return bool(label) and len(label.split()) <= words and len(label) <= size and not WEAK_LABEL.match(label) and re.match(r"[^\W\d_]", label)


def span(source, relations):
    """Smallest contiguous fragment containing every cited relation."""
    start = min(r["evidence"]["start"] for r in relations)
    return source[start:max(r["evidence"]["end"] for r in relations)]


def slug(text, prefix="k"):
    return prefix + "_" + hashlib.sha256(text.encode()).hexdigest()[:10]


def rotate(items, amount):
    amount %= max(1, len(items))
    return items[amount:] + items[:amount]


# Taxonomies ---------------------------------------------------------------

def taxonomy(source, graph):
    """Disjoint sibling groups: [{'label', 'members': [{'label', 'reason', 'relation'}]}]."""
    groups, homes = {}, {}
    for relation in graph["relations"]:
        stated = relation.get("membership")
        if not stated or not usable(stated["category"]):
            continue
        key = label_key(stated["category"])
        group = groups.setdefault(key, {"key": key, "label": stated["category"], "members": {}})
        for member in stated["members"]:
            if usable(member):
                homes.setdefault(label_key(member), set()).add(key)
                group["members"].setdefault(label_key(member), {"label": member, "reason": stated["reason"], "relation": relation})
    # Compare siblings, not a group with its own subgroups, and drop shared members.
    leaves = [g for g in groups.values() if not set(g["members"]) & set(groups)]
    for group in leaves:
        group["members"] = [m for k, m in group["members"].items() if len(homes[k]) == 1 and k != group["key"]]
        kept = []
        for member in group["members"]:
            if len(span(source, [m["relation"] for m in kept] + [member["relation"]])) <= MAX_EVIDENCE:
                kept.append(member)
        group["members"] = kept
    return sorted((g for g in leaves if g["members"]), key=lambda g: -len(g["members"]))[:MAX_ZONES]


def deal(groups, turn):
    """Up to six objects, every zone represented; later turns prefer unused examples."""
    hands = [rotate(g["members"], turn * max(1, MAX_ITEMS // len(groups))) for g in groups]
    dealt = [[] for _ in groups]
    while sum(map(len, dealt)) < MAX_ITEMS and any(hands):
        for hand, own in zip(hands, dealt):
            if hand and sum(map(len, dealt)) < MAX_ITEMS:
                own.append(hand.pop(0))
    return dealt


def classification(source, graph, opportunity, turn=0):
    groups = opportunity.facts
    dealt = deal(groups, turn)
    zones = [{"id": slug(g["key"], "zona"), "label": capital(g["label"])} for g in groups]
    names = [" ".join(z["label"].split()).casefold() for z in zones]
    items, rules, required = [], [], []
    for group, zone, members in zip(groups, zones, dealt):
        trait = slug(group["key"], "rasgo")
        for member in members:
            clue = capital(member["reason"]) + "." if member["reason"] else ""
            if not clue or any(n in " ".join(clue.split()).casefold() for n in names):
                clue = "La ficha perdió su etiqueta. ¿Qué dicen tus apuntes sobre este caso?"
            items.append({"id": slug(label_key(member["label"]), "ficha"), "label": capital(member["label"]), "clue": clue, "properties": [trait]})
        reasons = list(dict.fromkeys(m["reason"] for m in members if m["reason"]))
        rule = slug(group["key"], "criterio")
        rules.append({"kind": "membership", "zone": zone["id"], "requires": [trait], "excludes": [], "ruleId": rule})
        required.append({"id": rule, "skill": f"{opportunity.id}.{slug(group['key'], 'grupo')}",
                         "description": f"«{zone['label']}»: {'; '.join(reasons[:2])}." if reasons else f"«{zone['label']}» reúne solo los casos que tus apuntes ponen en ese grupo.",
                         "evidence": span(source, [m["relation"] for m in members])})
    required.append({"id": "todo_clasificado", "skill": opportunity.id + ".completo", "description": "Cada caso tiene un grupo; ninguno queda sin lugar.",
                     "evidence": required[0]["evidence"]})
    return {"archetype": "classification_zones", "schemaVersion": 1,
            "properties": [{"id": slug(g["key"], "rasgo"), "label": capital(g["label"])} for g in groups],
            "items": items, "zones": zones, "classificationRules": rules,
            "goals": [{"kind": "all_classified", "ruleId": "todo_clasificado"}]}, required


# Processes ----------------------------------------------------------------

def longest_chain(graph):
    """[(label, relation to the next stage)] of the longest consistent stated order."""
    labels, following = {}, {}
    for relation in graph["relations"]:
        order = relation.get("order")
        if not order or not (usable(order["before"], 9, 60) and usable(order["after"], 9, 60)):
            continue
        before, after = label_key(order["before"]), label_key(order["after"])
        labels.setdefault(before, order["before"])
        labels.setdefault(after, order["after"])
        following.setdefault(before, {}).setdefault(after, relation)
    best, resolved, active = {}, set(), set()

    def visit(stage):
        if stage in active:
            return False
        if stage in resolved:
            return True
        active.add(stage)
        best[stage] = [stage]
        for after in following.get(stage, {}):
            if not visit(after):
                return False
            if len(best[after]) + 1 > len(best[stage]):
                best[stage] = [stage] + best[after]
        active.discard(stage)
        resolved.add(stage)
        return True

    if not all(visit(stage) for stage in labels):
        return []  # The text contradicts itself; any "correct" order would be invented.
    chain = max(best.values(), key=len, default=[])
    return [{"key": s, "label": labels[s], "relation": following[s][n] if n else None} for s, n in zip(chain, chain[1:] + [None])]


def windows(chain):
    """Long processes become consecutive walks that share their joining stage."""
    parts, start = [], 0
    while len(chain) - start >= MIN_STAGES:
        parts.append(chain[start:start + MAX_STAGES])
        start += MAX_STAGES - 1
    return parts


def timeline(source, graph, opportunity, turn=0):
    chain = opportunity.facts
    ids = {s["key"]: slug(s["key"], "etapa") for s in chain}
    rules, required = [], []
    for stage, after in zip(chain, chain[1:]):
        rule = slug(stage["key"] + ">" + after["key"], "orden")
        rules.append({"kind": "precedence", "before": ids[stage["key"]], "after": ids[after["key"]], "ruleId": rule})
        required.append({"id": rule, "skill": opportunity.id + ".orden",
                         "description": f"«{capital(stage['label'])}» va antes que «{capital(after['label'])}».",
                         "evidence": stage["relation"]["evidence"]["quote"]})
    required.append({"id": "proceso_completo", "skill": opportunity.id + ".completo", "description": "El proceso termina cuando ocurren todas sus etapas.",
                     "evidence": required[0]["evidence"]})
    return {"archetype": "timeline_path", "schemaVersion": 1,
            "stages": [{"id": ids[s["key"]], "label": capital(s["label"]), "optional": False, "duration": 1} for s in chain],
            "timelineRules": rules,
            "goals": [{"kind": "complete", "stages": [ids[s["key"]] for s in chain], "order": "strict", "ruleId": "proceso_completo"}]}, required


# Dependencies -------------------------------------------------------------

def links(source, graph):
    """The best supported family of direct links: (family, verb, [{'source','target',...}])."""
    concepts = {c["id"]: c["label"] for c in graph["concepts"]}
    best = None
    for name, pattern, verb in FAMILIES:
        edges, labels, relations = {}, {}, []
        for relation in graph["relations"]:
            if "connection" not in relation["features"] or "membership" in relation or "order" in relation or not pattern.search(relation["predicate"]):
                continue
            origin = term(TAIL.split(concepts[relation["subject"]], maxsplit=1)[0])
            targets = [term(t) for t in LIST_SEPARATOR.split(TAIL.split(BECAUSE.split(concepts[relation["object"]], maxsplit=1)[0], maxsplit=1)[0])]
            targets = [t for t in targets if t]
            if not usable(origin) or not targets or not all(map(usable, targets)) or re.search(r"\b(?:no|nunca|not|never)\s*$", concepts[relation["subject"]], re.I):
                continue
            if len(span(source, relations + [relation])) > MAX_EVIDENCE:
                continue
            fresh = {(label_key(origin), label_key(t)): t for t in targets if label_key(t) != label_key(origin)}
            nodes = set(labels) | {n for pair in fresh for n in pair}
            if len(nodes) > 8 or len(edges) + len(fresh) > 6:
                continue
            labels.setdefault(label_key(origin), origin)
            for (a, b), label in fresh.items():
                labels.setdefault(b, label)
                edges.setdefault((a, b), relation)
            relations.append(relation)
        if any((b, a) in edges for a, b in edges):
            continue
        # A link already implied by a longer route would be a decorative requirement.
        direct = {pair: r for pair, r in edges.items() if not _reaches(set(edges) - {pair}, *pair)}
        direct = _connected(direct)
        relations = list({r["id"]: r for r in direct.values()}.values())
        nodes = {n for pair in direct for n in pair}
        if len(direct) >= 2 and len(relations) >= 2 and len(nodes) >= 3 and (best is None or len(direct) > len(best["edges"])):
            best = {"family": name, "verb": verb, "labels": {n: labels[n] for n in labels if n in nodes},
                    "edges": [{"source": a, "target": b, "relation": r} for (a, b), r in direct.items()], "relations": relations}
    return best


def _connected(edges):
    """Largest group of links that touch each other; loose pairs are not a network."""
    parts = []
    for pair in edges:
        joined = [part for part in parts if part & set(pair)]
        parts = [part for part in parts if part not in joined] + [set(pair).union(*joined)]
    largest = max(parts, key=len, default=set())
    return {pair: relation for pair, relation in edges.items() if pair[0] in largest}


def _reaches(pairs, origin, target):
    seen, pending = set(), [origin]
    while pending:
        node = pending.pop()
        for a, b in pairs:
            if a == node and b not in seen:
                if b == target:
                    return True
                seen.add(b)
                pending.append(b)
    return False


def network(source, graph, opportunity, turn=0):
    facts = opportunity.facts[0]
    ids = {key: slug(key, "nodo") for key in facts["labels"]}
    true = [(e["source"], e["target"]) for e in facts["edges"]]
    # Reversed links first: direction is the most common misconception.
    decoys = [(b, a) for a, b in true] + [(a, b) for a in ids for b in ids if a != b and (a, b) not in true and (b, a) not in true]
    room = min(12 - len(true), max(3, len(true)))
    chosen = true + decoys[:room]
    required = [{"id": "enlaces_validos", "skill": opportunity.id + ".direccion",
                 "description": f"Un cable solo sirve si tus apuntes dicen que el origen {facts['verb']} el destino.", "evidence": span(source, facts["relations"])}]
    goals = []
    for edge in facts["edges"]:
        rule = slug(edge["source"] + ">" + edge["target"], "meta")
        goals.append({"source": ids[edge["source"]], "target": ids[edge["target"]], "ruleId": rule})
        required.append({"id": rule, "skill": opportunity.id + ".relaciones",
                         "description": f"«{capital(facts['labels'][edge['source']])}» {facts['verb']} «{capital(facts['labels'][edge['target']])}».",
                         "evidence": edge["relation"]["evidence"]["quote"]})
    return {"archetype": "node_connect", "schemaVersion": 1,
            "nodes": [{"id": ids[k], "label": capital(label), "kind": ids[k]} for k, label in facts["labels"].items()],
            "edges": sorted(({"id": slug(a + ">" + b, "cable"), "source": ids[a], "target": ids[b]} for a, b in chosen), key=lambda e: e["id"]),
            "connectionRules": [{"kind": "compatible", "allowed": [{"sourceKind": ids[a], "targetKind": ids[b]} for a, b in true], "ruleId": "enlaces_validos"}],
            "goals": goals}, required


BUILDERS = {"classification_zones": classification, "timeline_path": timeline, "node_connect": network}


def opportunities(source, prefix="tema"):
    """Every objective this lesson can support, strongest structure first."""
    graph, found = build_structure_graph(source), []
    groups = taxonomy(source, graph)
    amount = sum(len(g["members"]) for g in groups)
    if len(groups) >= 2 and len(groups) ** min(amount, MAX_ITEMS) >= 10 and len({m["relation"]["id"] for g in groups for m in g["members"]}) >= 2:
        names = [capital(g["label"]) for g in groups]
        found.append(Opportunity(prefix + "_grupos", "classification_zones", "Grupos: " + listing(names),
                                 "Distinguir " + quoted(names) + " por lo que caracteriza a cada grupo",
                                 names + [capital(m["label"]) for g in groups for m in g["members"]],
                                 list(dict.fromkeys(m["relation"]["id"] for g in groups for m in g["members"])), groups, 2 * min(amount, MAX_ITEMS) + 1))
    parts = windows(longest_chain(graph))
    for number, chain in enumerate(parts, 1):
        first, last = capital(chain[0]["label"]), capital(chain[-1]["label"])
        found.append(Opportunity(prefix + "_proceso" + (str(number) if len(parts) > 1 else ""), "timeline_path", f"Proceso: {first} → {last}",
                                 f"Ordenar el proceso que va de «{first}» a «{last}»",
                                 [capital(s["label"]) for s in chain], [s["relation"]["id"] for s in chain[:-1]], chain, len(chain) + 1))
    facts = links(source, graph)
    if facts:
        labels = [capital(v) for v in facts["labels"].values()]
        found.append(Opportunity(prefix + "_vinculos", "node_connect", "Relaciones: " + listing(labels[:3]),
                                 "Reconstruir los vínculos entre " + quoted(labels[:4]),
                                 labels, [r["id"] for r in facts["relations"]], [facts], 2 * len(facts["edges"]) + 1))
    return graph, found


def listing(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + (" e " if re.match(r"h?i(?!e)", names[-1], re.I) else " y ") + names[-1]


def quoted(names):
    return listing([f"«{n}»" for n in names])


def design(source, graph, opportunity, story, *, turn=0, suffix=""):
    """A complete blueprint puzzle; the story is fiction, every rule cites the material."""
    mechanics, required = BUILDERS[opportunity.archetype](source, graph, opportunity, turn)
    return {"id": opportunity.id + suffix, "title": story["title"], "objective": opportunity.objective, "introduction": story["introduction"],
            "reflection": story["reflection"], "hint": story["hint"], "role": "challenge",
            "knowledge": {"concept": opportunity.concept, "learning_action": story["action"], "requiredRules": required}, "mechanics": mechanics}
