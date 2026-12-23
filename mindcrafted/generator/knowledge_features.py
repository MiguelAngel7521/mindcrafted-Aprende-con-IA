"""Source-first structural graph, independent of puzzle designs and renderers.

A deliberately bounded bilingual relation grammar, not a semantic truth oracle.
Every accepted edge retains exact source offsets; externally supplied graphs are
recomputed before use. Unsupported prose yields fewer edges, never invented ones.
"""
from dataclasses import dataclass
import hashlib
import re
import unicodedata

MAX_SOURCE_CHARS = 60000
MAX_RELATIONS = 512
BINARY_COMPATIBILITY = re.compile(r'\b(?:son|are) (incompatibles?|compatibles?)(?:[: ,]|$)', re.I)
# Predicates require nonempty subject and object; lists of topic words are not edges.
PREDICATE = re.compile(
    r'\b(?:depende(?:n)?\s+(?:únicamente\s+)?del?|depends?\s+on|'
    r'conecta(?:do|n)?\s+(?:con|a)|connects?\s+to|relacion(?:a|es?)\s+(?:con|entre)|'
    r'recibe(?:n)?|receives?|extrae(?:n)?|extracts?|produce(?:n)?|produces?|ajusta|'
    r'permite(?:n)?|allows?|requiere(?:n)?|requires?|utiliza(?:n)?|uses?|aprende\s+con|'
    r'encuentra|reconoce|impulsa|contiene|contains?|incluye|includes?|'
    r'necesita(?:n)?|needs?|consume(?:n)?|consumes?|asigna(?:da|do|n)?|allocates?|'
    r'debe(?:n)?|must|cannot|no puede|limits?|supera(?:r|n)?|exceeds?|'
    r'es compatible con|is compatible with|es incompatible con|is incompatible with)\b|→|->', re.I)
RESOURCE = re.compile(r'\b(?:carga\w*|capacidad\w*|recurso\w*|presupuesto\w*|load\w*|capacity|resources?|budget\w*)\b', re.I)
CONTROL = re.compile(r'\b(?:configur\w*|component\w*|parámetr\w*|parameter\w*|modo\w*|modes?|módulo\w*|modules?|opci[oó]n\w*|estado\w*|states?)\b', re.I)
ALLOCATION = re.compile(r'requier|asign|super|necesita|consume|máximo|require|exceed|limit|allocat', re.I)
CONFIGURATION = re.compile(r'requier|necesita|depend|incompatible|no puede|compatible|debe|permite|require|must|cannot', re.I)
INTENTS = ('explore', 'connect', 'distribute', 'configure', 'classify', 'order')
# Taxonomy and process grammar. Labels are always literal substrings of the source.
ARTICLE = re.compile(r'^(?:(?:el|la|los|las|un|una|unos|unas|lo|the|an?|al|del|a los|a las|a la|de los|de las|de la|de|también|also)\s+)+', re.I)
BECAUSE = re.compile(r',?\s+(?:porque|ya que|debido a que|pues|because|since)\s+', re.I)
MEMBER_OF = re.compile(
    r'^(?P<members>.+?)\s+(?:(?:es|son|is|are)\s+(?:(?:un|una|unos|unas|an?|the)\s+)?(?:tipos?|clases?|ejemplos?|formas?|variedad(?:es)?|types?|kinds?|class(?:es)?|examples?|forms?)\s+(?:de|of)'
    r'|pertenecen?\s+(?:al?|a los|a las)(?:\s+(?:grupo|clase|categoría|familia|reino)\s+de)?|belongs?\s+to|se\s+clasifican?\s+(?:como|en|entre|dentro de)|(?:is|are)\s+classified\s+as|(?:is|are)\s+classed\s+as)\s+(?P<category>.+)$', re.I)
IS_A_BECAUSE = re.compile(r'^(?P<members>.+?)\s+(?:es|son|is|are)\s+(?:(?:un|una|unos|unas|an?)\s+)?(?P<category>[^,:]+)$', re.I)
GROUP_OF = re.compile(
    r'^(?P<category>.+?)(?:\s+(?:incluyen?|comprenden?|agrupan?|engloban?|includes?|comprises?|groups?)\s+(?:a\s+)?|:\s+)(?P<members>.+)$', re.I)
GROUP_HEAD = re.compile(r'^(?:(?:los|las|the)\s+)?(?:(?:principales|main)\s+)?(?:tipos?|clases?|ejemplos?|categorías?|types?|kinds?|examples?|classes)\s+(?:de|of)\s+', re.I)
LIST_SEPARATOR = re.compile(r'\s*,\s*(?:(?:y|e|and)\s+)?|\s+(?:y|e|and)\s+', re.I)
ORDER_PATTERNS = tuple((re.compile(pattern, re.I), forward) for pattern, forward in (
    (r'^(?:después|luego)\s+de(?:l| que)?\s+(?P<a>[^,]+),\s*(?P<b>.+)$', True),
    (r'^(?:tras|after)\s+(?P<a>[^,]+),\s*(?P<b>.+)$', True),
    (r'^(?:antes\s+de(?:l| que)?|before)\s+(?P<a>[^,]+),\s*(?P<b>.+)$', False),
    (r'^(?P<a>.+?),?\s+(?:(?:ocurre|sucede|va|viene|empieza|termina|se\s+realiza|happens?|occurs?|comes?|goes)n?\s+)?(?:(?:justo|siempre|inmediatamente|just|always|immediately)\s+)?(?:antes\s+de(?:l| que)?|before)\s+(?P<b>.+)$', True),
    (r'^(?P<a>.+?),?\s+(?:(?:ocurre|sucede|va|viene|empieza|se\s+realiza|happens?|occurs?|comes?|goes)n?\s+)?(?:(?:justo|siempre|inmediatamente|just|always|immediately)\s+)?(?:después\s+de(?:l| que)?|tras|after)\s+(?P<b>.+)$', False),
    (r'^(?P<a>.+?)\s+(?:es\s+seguid[oa]\s+(?:por|de)|son\s+seguid[oa]s\s+(?:por|de)|(?:is|are)\s+followed\s+by|preceden?\s+al?|precedes?|dan?\s+(?:paso|lugar|origen)\s+al?|conducen?\s+al?|leads?\s+to|causan?|causes?|provocan?|originan?)\s+(?P<b>.+)$', True),
    (r'^(?P<a>.+?)\s+(?:siguen?\s+al?|follows?)\s+(?P<b>.+)$', False)))
CHAIN_START = re.compile(r'^(?:primero|en primer lugar|first|firstly)\b[,:]?\s*', re.I)
CHAIN_LINK = re.compile(r'\s*(?:,|\by\b|\band\b|:)?\s*\b(?:luego|después|a continuación|entonces|seguidamente|finalmente|por último|then|next|after that|finally|lastly)\b[,:]?\s*', re.I)
STEP_LINE = re.compile(r'^[ \t]*(?P<cue>(?:paso|etapa|fase|step|stage|phase)\s+)?(?P<n>\d{1,2})\s*[.):-]\s+(?P<text>\S[^\n]{2,160})$', re.I | re.M)
PROCESS_CUE = re.compile(r'\b(?:pasos?|etapas?|fases?|procesos?|ciclos?|secuencias?|procedimientos?|algoritmos?|steps?|stages?|phases?|process|procedure|cycle|sequence)\b', re.I)
BULLET_LIST = re.compile(r'^[ \t]*(?:[•*-]\s+)?(?P<head>[^\n:.;]{3,80}):[ \t]*(?P<items>(?:\n[ \t]*[•*-][ \t]+[^\n:]{2,80}(?=\n|$)){2,12})', re.M)
MAX_LABEL_WORDS = 9
NUMBER = re.compile(r'\b(?:\d+(?:[.,]\d+)?|cero|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|zero|two|three|four|five|six|seven|eight|nine|ten)\b', re.I)


def normalized(text):
    return ' '.join(text.split()).casefold()


def _id(kind, text):
    return kind + '_' + hashlib.sha256(text.encode()).hexdigest()[:24]


def term(text):
    """A label without leading articles or trailing punctuation; still literal text."""
    return ARTICLE.sub('', text.strip(' \t\r,:;()"«»')).strip()


def label_key(label):
    """Compare labels across number, accents and case: 'Mamíferos' and 'mamífero' are one group."""
    plain = ''.join(c for c in unicodedata.normalize('NFD', term(label).casefold()) if not unicodedata.combining(c))
    return ' '.join(re.sub(r'(?<=[nrldz])es$|(?<=[aeiou])s$', '', word) for word in re.findall(r'\w+', plain))


def _labels(*values):
    return all(v and re.search(r'\w', v) and len(v.split()) <= MAX_LABEL_WORDS and len(v) <= 80 for v in values)


def membership(quote):
    """{'category', 'members', 'reason'} stated by one sentence, or None."""
    parts = BECAUSE.split(quote.strip(), maxsplit=1)
    head, reason = parts[0], parts[1].strip() if len(parts) == 2 else None
    match = MEMBER_OF.match(head) or (IS_A_BECAUSE.match(head) if reason else None)
    listed = False
    if match is None:
        match = GROUP_OF.match(head)
        listed = True
    if match is None:
        return None
    category = term(GROUP_HEAD.sub('', match['category'].strip()) if listed else match['category'])
    members = [term(m) for m in LIST_SEPARATOR.split(match['members'])]
    members = list(dict.fromkeys(m for m in members if m))
    if not _labels(category, *members) or len(members) > 12 or category.casefold() in {m.casefold() for m in members}:
        return None
    if listed and (len(members) < 2 or len(category.split()) > 5 or PREDICATE.search(match['members'])):
        return None
    return {'category': category, 'members': members, 'reason': reason}


def _bullet_groups(source):
    """'Mamíferos:' followed by bullets states the same membership as one sentence."""
    for match in BULLET_LIST.finditer(source):
        category = term(GROUP_HEAD.sub('', match['head'].strip()))
        members = list(dict.fromkeys(term(re.sub(r'^[ \t]*[•*-][ \t]+', '', line)).rstrip('.') for line in match['items'].strip('\n').splitlines()))
        if (len(members) >= 2 and len(category.split()) <= 5 and _labels(category, *members)
                and not PROCESS_CUE.search(match['head']) and not any(PREDICATE.search(m) for m in members)
                and category.casefold() not in {m.casefold() for m in members}):
            yield {'category': category, 'members': members, 'reason': None}, match.start('head'), match.end('items')


def precedence(quote):
    """{'before', 'after'} stated by one sentence, or None."""
    for pattern, forward in ORDER_PATTERNS:
        match = pattern.match(quote.strip())
        if match:
            first, second = term(match['a']), term(BECAUSE.split(match['b'], maxsplit=1)[0])
            if _labels(first, second) and first.casefold() != second.casefold():
                return {'before': first if forward else second, 'after': second if forward else first}
    return None


def _process_steps(source):
    """Consecutive (before, after, start, end) from numbered procedures and 'primero… luego…'."""
    previous = None
    for match in STEP_LINE.finditer(source):
        number, text = int(match['n']), match['text'].rstrip(' .;\r')
        step = {'n': number, 'text': text, 'start': match.start('text'), 'end': match.start('text') + len(text)}
        gap = source[previous['line_end']:match.start()] if previous else ''
        follows = previous and number == previous['n'] + 1 and gap.count('\n') <= 2 and not gap.strip()
        if follows:
            cued = previous['cued']
        else:
            before = [line for line in source[:match.start()].splitlines() if line.strip()][-1:]
            cued = bool(match['cue'] or before and PROCESS_CUE.search(before[0]))
        step.update(cued=cued, line_end=match.end())
        if follows and cued:
            yield previous['text'], text, previous['start'], step['end']
        previous = step
    for segment in re.finditer(r'[^\n.;]+', source):
        opening = CHAIN_START.match(segment.group().lstrip(' •\t'))
        if not opening:
            continue
        offset = segment.end() - len(segment.group().lstrip(' •\t')) + opening.end()
        steps, cursor = [], offset
        for link in CHAIN_LINK.finditer(source, offset, segment.end()):
            steps.append((cursor, link.start()))
            cursor = link.end()
        steps.append((cursor, segment.end()))
        steps = [(a, a + len(source[a:b].rstrip(' ,\r'))) for a, b in steps if source[a:b].strip(' ,\r')]
        for (a, b), (c, d) in zip(steps, steps[1:]):
            yield source[a:b], source[c:d], a, d


def build_structure_graph(source):
    if not isinstance(source, str) or len(source) > MAX_SOURCE_CHARS:
        raise ValueError('SOURCE_BOUNDS_ERROR: expected text of at most 60000 characters')
    concepts, relations, seen = {}, [], set()
    fact_count = 0
    for segment in re.finditer(r'[^\n.;]+', source):
        raw = segment.group()
        quote = raw.strip(' •\t\r')
        text = normalized(quote)
        if len(text) < 15 or text in seen:
            continue
        seen.add(text)
        fact_count += 1
        pair = BINARY_COMPATIBILITY.search(quote)
        belongs, order = membership(quote), precedence(quote)
        endpoints = re.split(r'\s+(?:y|and)\s+', quote[:pair.start()], maxsplit=1, flags=re.I) if pair else []
        match = PREDICATE.search(quote)
        if len(endpoints) == 2:
            left, right, predicate = endpoints[0], endpoints[1], pair.group(1)
            belongs = order = None
        elif match and not (belongs or order):
            left, right = quote[:match.start()].strip(), quote[match.end():].strip()
            predicate = match.group()
        elif belongs or order:
            order = None if belongs else order
            left, right = (belongs['members'][0], belongs['category']) if belongs else (order['before'], order['after'])
            predicate = 'pertenece a' if belongs else 'antes de'
        else:
            continue
        left, right = left.strip(), right.strip()
        if not left or not right or not re.search(r'\w', left) or not re.search(r'\w', right):
            continue
        subject, target = (_id('concept', normalized(v)) for v in (left, right))
        if subject == target:
            continue
        concepts[subject] = {'id': subject, 'label': left}
        concepts[target] = {'id': target, 'label': right}
        start = segment.start() + raw.index(quote)
        # A plain enumeration ("Y incluye a, b") is also a link; taxonomies and processes are not.
        tags = ['connection'] if len(endpoints) == 2 or match and not order and not (belongs and belongs['reason']) else []
        if re.search(r'depend|requiere|require|necesita|needs?', predicate, re.I):
            tags.append('dependency')
        if RESOURCE.search(quote) and ALLOCATION.search(quote):
            tags.append('resource')
        if CONTROL.search(quote) and CONFIGURATION.search(quote):
            tags.append('configuration')
        if re.search(r'capacidad|capacity|presupuesto|budget|no debe superar|no puede superar|cannot exceed|at most', quote, re.I):
            tags.append('capacity')
        if re.search(r'incompatib|compatib', quote, re.I):
            tags.append('compatibility')
        if re.search(r'debe|must|requiere|requires?|cannot|no puede|limit', quote, re.I):
            tags.append('constraint')
        if re.search(r'component|módulo|module', quote, re.I):
            tags.append('component')
        if re.search(r'parámetr|parameter|\bmodo\b|\bmode\b', quote, re.I):
            tags.append('parameter')
        if NUMBER.search(right):
            tags.append('quantity')
        if 'quantity' in tags and 'capacity' in tags:
            tags.append('quantifiedCapacity')
        relation = {'id': _id('relation', text), 'subject': subject, 'object': target,
                    'predicate': predicate, 'features': tags,
                    'evidence': {'start': start, 'end': start + len(quote), 'quote': quote}}
        if belongs:
            tags.append('classification')
            relation['membership'] = belongs
        if order:
            tags.append('sequence')
            relation['order'] = order
        relations.append(relation)
        if len(relations) > MAX_RELATIONS:
            raise ValueError('SOURCE_BOUNDS_ERROR: too many grounded relations')
    for group, start, end in _bullet_groups(source):
        quote = source[start:end]
        text = normalized(quote)
        if text in seen:
            continue
        seen.add(text)
        subject, target = (_id('concept', normalized(v)) for v in (group['members'][0], group['category']))
        concepts.setdefault(subject, {'id': subject, 'label': group['members'][0]})
        concepts.setdefault(target, {'id': target, 'label': group['category']})
        relations.append({'id': _id('relation', text), 'subject': subject, 'object': target, 'predicate': 'pertenece a',
                          'features': ['classification'], 'membership': group,
                          'evidence': {'start': start, 'end': end, 'quote': quote}})
        if len(relations) > MAX_RELATIONS:
            raise ValueError('SOURCE_BOUNDS_ERROR: too many grounded relations')
    for before, after, start, end in _process_steps(source):
        before, after, quote = term(before), term(after), source[start:end]
        text = normalized(quote)
        if text in seen or not _labels(before, after) or before.casefold() == after.casefold():
            continue
        seen.add(text)
        subject, target = _id('concept', normalized(before)), _id('concept', normalized(after))
        concepts.setdefault(subject, {'id': subject, 'label': before})
        concepts.setdefault(target, {'id': target, 'label': after})
        relations.append({'id': _id('relation', text), 'subject': subject, 'object': target,
                          'predicate': 'antes de', 'features': ['sequence'], 'order': {'before': before, 'after': after},
                          'evidence': {'start': start, 'end': end, 'quote': quote}})
        if len(relations) > MAX_RELATIONS:
            raise ValueError('SOURCE_BOUNDS_ERROR: too many grounded relations')
    return {'format': 'mindcrafted-educational-structure', 'version': 1,
            'sourceHash': hashlib.sha256(source.encode()).hexdigest(), 'sourceLength': len(source),
            'factCount': fact_count, 'concepts': list(concepts.values()), 'relations': relations}


def validate_structure_graph(graph, source):
    if graph != build_structure_graph(source):
        raise ValueError('GROUNDING_ERROR: structure, predicates or evidence differ from source analysis')


@dataclass(frozen=True)
class LearningObjective:
    id: str
    text: str
    relation_ids: tuple[str, ...] | None = None
    concept_ids: tuple[str, ...] | None = None
    intent: str = 'explore'

    def __post_init__(self):
        if (not isinstance(self.id, str) or not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_-]{0,63}', self.id)
                or not isinstance(self.text, str) or not 1 <= len(self.text) <= 2000
                or self.intent not in INTENTS):
            raise ValueError('OBJECTIVE_ERROR: id, text and supported intent required')
        for ids in (self.relation_ids, self.concept_ids):
            if ids is not None and (not isinstance(ids, tuple) or len(ids) > 1024 or any(not isinstance(i, str) for i in ids)):
                raise ValueError('OBJECTIVE_ERROR: references must be bounded tuples of IDs')


def scoped_relations(graph, objective):
    relations = graph['relations']
    if objective.relation_ids is not None:
        ids = set(objective.relation_ids)
        if not ids <= {r['id'] for r in relations}:
            raise ValueError('REFERENCE_ERROR: objective has unknown relations')
        relations = [r for r in relations if r['id'] in ids]
    if objective.concept_ids is not None:
        ids = set(objective.concept_ids)
        if not ids <= {c['id'] for c in graph['concepts']}:
            raise ValueError('REFERENCE_ERROR: objective has unknown concepts')
        relations = [r for r in relations if {r['subject'], r['object']} <= ids]
    return relations


def sequence_depth(relations):
    """Longest causal chain; zero when the stated order contradicts itself."""
    following = {}
    for r in relations:
        if 'order' in r:
            before, after = (label_key(r['order'][k]) for k in ('before', 'after'))
            following.setdefault(before, set()).add(after)
            following.setdefault(after, set())
    depth, pending = dict.fromkeys(following, 1), dict.fromkeys(following, 0)
    for targets in following.values():
        for target in targets:
            pending[target] += 1
    ready, visited = [s for s, n in pending.items() if not n], 0
    while ready:
        stage = ready.pop()
        visited += 1
        for target in following[stage]:
            depth[target] = max(depth[target], depth[stage] + 1)
            pending[target] -= 1
            if not pending[target]:
                ready.append(target)
    return max(depth.values(), default=0) if visited == len(following) else 0


def extract_features(graph, source, objective):
    validate_structure_graph(graph, source)
    relations = scoped_relations(graph, objective)
    features = {name + 'Count': sum(name in r['features'] for r in relations) for name in
                ('dependency', 'connection', 'resource', 'capacity', 'quantity', 'constraint',
                 'component', 'parameter', 'compatibility', 'configuration', 'quantifiedCapacity',
                 'classification', 'sequence')}
    features['featureEvidence'] = {tag: [r['id'] for r in relations if tag in r['features']]
                                   for tag in ('connection', 'resource', 'configuration', 'quantifiedCapacity',
                                               'classification', 'sequence')}
    groups = [r['membership'] for r in relations if 'membership' in r]
    features.update(categoryCount=len({label_key(g['category']) for g in groups}),
                    memberCount=len({label_key(m) for g in groups for m in g['members']}),
                    criterionCount=sum(g['reason'] is not None for g in groups),
                    sequenceDepth=sequence_depth(relations))
    features.update(conceptCount=len({r[k] for r in relations for k in ('subject', 'object')}),
                    relationCount=len(relations), relationIds=[r['id'] for r in relations])
    return features


def objective_from_evidence(graph, text, quotes, *, objective_id='puzzle', intent='explore'):
    """Use only complete source relations actually cited by this learning objective."""
    evidence = [normalized(q) for q in quotes]
    ids = tuple(r['id'] for r in graph['relations'] if any(normalized(r['evidence']['quote']) in q for q in evidence))
    return LearningObjective(objective_id, text, relation_ids=ids, intent=intent)
