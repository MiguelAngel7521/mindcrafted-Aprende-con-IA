"""Measure mechanic variety over a corpus. Observes the selector; never steers it."""
from collections import Counter

from .archetypes import NAMES
from .knowledge_features import LearningObjective, build_structure_graph
from .mechanic_selector import MechanicSelector, PROFILE_BY_ID

MAX_SHARE = .8


def select_corpus(materials):
    """One selection per material objective, carrying the history a real campaign would have."""
    selector, history, rows = MechanicSelector(), [], []
    for material in materials:
        graph = build_structure_graph(material['source'])
        objective = LearningObjective(material['id'], material.get('objective', 'Comprender el material'),
                                      intent=material.get('intent', 'explore'))
        report = selector.select(graph, material['source'], objective, history=history[-12:])
        chosen = report['selectedMechanic']
        rows.append({'id': material['id'], 'subject': material.get('subject'), 'status': report['status'],
                     'eligible': report['eligibleMechanics'], 'selected': chosen, 'margin': report['margin'],
                     'fit': max((c['score'] for c in report['candidates']), default=0), 'reason': report['reason']})
        if chosen:
            history.append(chosen)
    return rows


def measure(rows):
    selected = [r['selected'] for r in rows if r['selected']]
    counts = Counter(selected)
    longest = run = 0
    for index, mechanic in enumerate(selected):
        run = run + 1 if index and mechanic == selected[index - 1] else 1
        longest = max(longest, run)
    # A repeat is avoidable only when another mechanic taught that objective equally well.
    avoidable = [r['id'] for previous, r in zip(rows, rows[1:]) if r['selected'] and r['selected'] == previous['selected']
                 and r['margin'] == 0]
    share = {name: round(counts[name] / max(1, len(selected)), 4) for name in NAMES}
    return {'objectives': len(rows), 'selected': len(selected), 'mechanicCounts': {n: counts[n] for n in NAMES},
            'mechanicShare': share, 'distinctMechanics': len(counts), 'dominantShare': max(share.values(), default=0),
            'longestConsecutiveRun': longest, 'avoidableRepeats': avoidable,
            'withoutMechanic': [r['id'] for r in rows if r['status'] == 'NO_ELIGIBLE_MECHANIC'],
            'ambiguous': [r['id'] for r in rows if r['status'] == 'AMBIGUOUS_MECHANIC_SELECTION'],
            'meanEducationalFit': round(sum(r['fit'] for r in rows if r['selected']) / max(1, len(selected)), 4)}


def verify(metrics, *, minimum=len(PROFILE_BY_ID)):
    """DIVERSITY_ERROR when a varied corpus collapses onto the same mechanic."""
    if metrics['distinctMechanics'] < minimum or metrics['dominantShare'] >= MAX_SHARE or metrics['avoidableRepeats']:
        raise ValueError(f"DIVERSITY_ERROR: {metrics['mechanicShare']} repeats={metrics['avoidableRepeats']}")
    return metrics
