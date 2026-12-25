"""Build data/core/lexicon.tsv from Open English WordNet 2024 and English VerbNet 3.4 (build-time only; the skill never needs this at runtime).

Setup: pip install "wn>=0.9"; python3 -c "import wn; wn.download('oewn:2024')"; git clone https://github.com/cu-clear/verbnet.git && git -C verbnet checkout ae8e9cfdc2c0d3414b748763612f1a0a34194cc1
Run:   python3 -I scripts/build_lexicon.py /path/to/verbnet/verbnet3.4 > data/core/lexicon.tsv
Synsets and VerbNet classes below are hand-chosen by definition check; the data is derived from them mechanically.
"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
import wn as wnlib

SYNSETS = {  # bridge id: Open English WordNet 2024 synset ids, chosen by definition check
    "threshold": ["oewn-15293950-n", "oewn-05720373-n"],
    "feedback_loop": ["oewn-13500583-n"],
    "buffering": ["oewn-08706162-n", "oewn-02914831-n", "oewn-14810100-n"],
    "bottleneck": ["oewn-13936007-n", "oewn-02563728-v"],
    "synchronization": ["oewn-13867436-n", "oewn-01003039-n"],
    "selection": ["oewn-13584949-n"],
    "redundancy": ["oewn-05738108-n", "oewn-07105130-n"],
    "phase_transition": ["oewn-07373176-n"],
    "signaling": ["oewn-06804229-n", "oewn-09208177-n"],
    "diffusion": ["oewn-13486733-n", "oewn-07346200-n"],
    "friction": ["oewn-11479937-n", "oewn-00713284-n"],
    "scarcity": ["oewn-05124253-n"],
    "hysteresis": ["oewn-11487718-n"],
    "turnover": ["oewn-13848434-n"],
    "amplification": ["oewn-05116624-n", "oewn-00366155-n"],
    "boundary": ["oewn-08529331-n", "oewn-13926085-n"],
    "oscillation": ["oewn-13549168-n", "oewn-07359766-n"],
    "delay": ["oewn-15297015-n", "oewn-01068087-n"],
    "saturation": ["oewn-13948221-n"],
    "homeostasis": ["oewn-14026652-n"],
    "adaptation": ["oewn-13448251-n"],
    "competition": ["oewn-01171059-n", "oewn-13859208-n"],
    "symbiosis": ["oewn-13864821-n"],
    "parasitism": ["oewn-13864614-n"],
    "cascade": ["oewn-08477163-n"],
    "catalysis": ["oewn-13465304-n"],
    "dormancy": ["oewn-14035282-n"],
    "emergence": ["oewn-07334509-n"],
    "hierarchy": ["oewn-08394537-n", "oewn-08392782-n"],
    "commons": ["oewn-08559867-n"],
    "incentive": ["oewn-09202673-n"],
    "tradeoff": ["oewn-01169250-n"],
    "pruning": ["oewn-00360969-n"],
    "leverage": ["oewn-11493538-n", "oewn-05163864-n"],
    "mimicry": ["oewn-01023338-n"],
    "inertia": ["oewn-11489163-n", "oewn-04642988-n"],
    "resonance": ["oewn-11498321-n"],
    "equilibrium": ["oewn-13957933-n"],
    "decay": ["oewn-13477888-n", "oewn-13477740-n"],
    "accumulation": ["oewn-00372821-n", "oewn-13446038-n"],
    "arbitrage": ["oewn-01095889-n"],
    "attrition": ["oewn-07371570-n", "oewn-13444788-n"],
    "bifurcation": ["oewn-00389518-n", "oewn-13909603-n"],
    "cooperation": ["oewn-01205394-n", "oewn-00412397-n"],
    "coordination": ["oewn-00808934-n"],
    "compression": ["oewn-07327841-n", "oewn-00617323-n"],
    "contagion": ["oewn-06293036-n", "oewn-07375247-n"],
    "convergence": ["oewn-07429340-n", "oewn-00147392-n"],
    "crowding": ["oewn-13956874-n"],
    "damping": ["oewn-00354075-n"],
    "debt": ["oewn-13418347-n", "oewn-06786148-n"],
    "disruption": ["oewn-00554210-n", "oewn-07381985-n"],
    "diversification": ["oewn-00196418-n"],
    "drift": ["oewn-13490877-n", "oewn-13491096-n"],
    "entropy": ["oewn-05019769-n"],
    "exploration": ["oewn-00947593-n", "oewn-00310889-n"],
    "filtering": ["oewn-03344588-n"],
    "fragmentation": ["oewn-00389018-n", "oewn-13505506-n"],
    "habituation": ["oewn-00195680-n"],
    "herding": ["oewn-08010997-n"],
    "imitation": ["oewn-01022878-n", "oewn-03567306-n"],
    "momentum": ["oewn-05036303-n", "oewn-05042975-n"],
    "monopoly": ["oewn-14467792-n", "oewn-14467580-n"],
    "noise": ["oewn-07444811-n"],
    "polarization": ["oewn-14025594-n"],
    "pooling": ["oewn-13391030-n", "oewn-08498380-n"],
    "ratchet": ["oewn-04062292-n"],
    "reciprocity": ["oewn-13863412-n"],
    "redistribution": ["oewn-01085274-n"],
    "regulation": ["oewn-14466900-n", "oewn-05854581-n"],
    "renewal": ["oewn-13569128-n", "oewn-01251399-n"],
    "reputation": ["oewn-06216934-n", "oewn-14462760-n"],
    "rhythm": ["oewn-04775267-n", "oewn-15313066-n"],
    "scaffolding": ["oewn-04148777-n"],
    "specialization": ["oewn-00584784-n", "oewn-13580985-n"],
    "stratification": ["oewn-13583531-n", "oewn-05081859-n"],
    "subsidy": ["oewn-13288037-n"],
    "succession": ["oewn-13584065-n"],
    "trust": ["oewn-05705941-n", "oewn-04902441-n"],
    "variance": ["oewn-06034344-n", "oewn-07381227-n"],
    "abundance": ["oewn-05122340-n"],
    "bias": ["oewn-06211643-n"],
    "bubble": ["oewn-05915845-n"],
    "clustering": ["oewn-07976557-n"],
    "collapse": ["oewn-14089685-n", "oewn-07375728-n"],
    "commitment": ["oewn-04654347-n", "oewn-01208643-n"],
    "complexity": ["oewn-04773530-n"],
    "concentration": ["oewn-05096011-n", "oewn-05045748-n"],
    "consensus": ["oewn-13995348-n"],
    "contrast": ["oewn-13877824-n"],
    "deadlock": ["oewn-14038832-n"],
    "deception": ["oewn-00753774-n", "oewn-06770936-n"],
    "decentralization": ["oewn-01240623-n"],
    "dependency": ["oewn-14024833-n"],
    "deterrence": ["oewn-09203015-n"],
    "dilution": ["oewn-00363485-n"],
    "displacement": ["oewn-00198459-n"],
    "efficiency": ["oewn-13843205-n"],
    "enclosure": ["oewn-00322782-n"],
    "erosion": ["oewn-13496741-n"],
    "escalation": ["oewn-00367672-n"],
    "exclusion": ["oewn-13958260-n"],
    "expansion": ["oewn-00366535-n"],
    "extinction": ["oewn-13986368-n"],
    "fatigue": ["oewn-14039832-n", "oewn-14487260-n"],
    "flexibility": ["oewn-05029623-n", "oewn-04666644-n"],
    "flow": ["oewn-07420493-n"],
    "focus": ["oewn-05712641-n"],
    "foresight": ["oewn-04900367-n"],
    "gradient": ["oewn-13881709-n"],
    "growth": ["oewn-13511546-n"],
    "identity": ["oewn-04625427-n"],
    "immunity": ["oewn-14550773-n"],
    "inflation": ["oewn-13520031-n"],
    "inheritance": ["oewn-13283812-n", "oewn-00084405-n"],
    "innovation": ["oewn-05641230-n", "oewn-03587827-n"],
    "integration": ["oewn-01239980-n"],
    "irreversibility": ["oewn-04747008-n"],
    "isolation": ["oewn-14438119-n"],
    "keystone": ["oewn-05702197-n"],
    "latency": ["oewn-15298227-n", "oewn-15322312-n"],
    "learning": ["oewn-05760541-n"],
    "maintenance": ["oewn-00268366-n"],
    "memory": ["oewn-05768199-n"],
    "migration": ["oewn-01125416-n"],
    "mutation": ["oewn-07439611-n"],
    "negotiation": ["oewn-07162900-n"],
    "niche": ["oewn-13949201-n"],
    "novelty": ["oewn-04807845-n"],
    "obsolescence": ["oewn-13545186-n"],
    "optimization": ["oewn-00260894-n"],
    "perception": ["oewn-05938922-n"],
    "persistence": ["oewn-05061281-n"],
    "pressure": ["oewn-05202630-n"],
    "recovery": ["oewn-13473520-n", "oewn-07434392-n"],
    "recursion": ["oewn-05856884-n"],
    "resilience": ["oewn-05027863-n"],
    "retaliation": ["oewn-01237823-n"],
    "scale": ["oewn-13837554-n"],
    "stability": ["oewn-04785640-n", "oewn-13993571-n"],
    "stress": ["oewn-14399593-n"],
    "substitution": ["oewn-00197334-n", "oewn-07458361-n"],
    "surplus": ["oewn-05127014-n"],
    "surprise": ["oewn-07312772-n"],
    "sustainability": ["oewn-05036760-n"],
    "synergy": ["oewn-13586113-n"],
    "tension": ["oewn-14567937-n"],
    "timing": ["oewn-05053160-n", "oewn-00808739-n"],
    "tolerance": ["oewn-05040565-n"],
    "transparency": ["oewn-04709475-n"],
    "uncertainty": ["oewn-04764142-n"],
    "vulnerability": ["oewn-14567533-n"],
    "waste": ["oewn-14880414-n"],
    "yield": ["oewn-00916463-n"],
    "capacity": ["oewn-13801586-n"],
    "chain": ["oewn-08392981-n"],
    "deficit": ["oewn-05121671-n"],
    "turbulence": ["oewn-11541422-n", "oewn-14002658-n"],
    "cohesion": ["oewn-14443868-n"],
    "interdependence": ["oewn-13864062-n"],
}

# Bridges whose WordNet hyponyms drift off the mechanism (phone numbers under signal, the Moho under boundary): synonyms only.
NO_HYPONYMS = {"signaling", "boundary", "adaptation", "inertia", "decay", "delay", "oscillation", "emergence", "equilibrium", "incentive", "hierarchy", "reputation", "entropy", "variance", "stratification", "regulation", "rhythm", "debt", "noise", "trust", "cooperation", "filtering", "imitation", "reciprocity", "herding", "convergence", "pooling", "compression", "coordination", "capacity", "chain", "cohesion", "collapse", "commitment", "complexity", "concentration", "consensus", "contrast", "deadlock", "decentralization", "deception", "deficit", "dependency", "deterrence", "dilution", "displacement", "efficiency", "enclosure", "erosion", "escalation", "exclusion", "expansion", "extinction", "fatigue", "flexibility", "focus", "foresight", "identity", "inflation", "inheritance", "innovation", "integration", "interdependence", "irreversibility", "isolation", "latency", "learning", "maintenance", "memory", "migration", "negotiation", "novelty", "obsolescence", "optimization", "perception", "persistence", "pressure", "recovery", "recursion", "resilience", "retaliation", "scale", "stability", "stress", "substitution", "surprise", "sustainability", "synergy", "tension", "timing", "tolerance", "transparency", "turbulence", "uncertainty", "vulnerability", "waste", "yield"}

# Hand-picked VerbNet classes. VerbNet classes verbs by syntax and argument structure, not by mechanism, so most
# bridges have no class that fits and are left empty; filling them from seed verbs produced unrelated classes
# (e.g. "freeze" -> weather-57, "amplify" -> the 295-verb other_cos-45.4).
CLASSES = {
    "threshold": ["exceed-90"],
    "buffering": ["absorb-39.8"],
    "signaling": ["instr_communication-37.4.1"],
    "amplification": ["overstate-37.12"],
    "boundary": ["contiguous_location-47.8"],
}

def verbnet_classes(root):
    """verb -> list of top-level and sub class ids, plus class -> members."""
    by_verb, members = {}, {}
    for f in sorted(Path(root).glob("*.xml")):
        for cls in ET.parse(f).getroot().iter("VNCLASS"):
            cid = cls.get("ID")
            names = [m.get("name") for m in cls.findall("MEMBERS/MEMBER")]
            members[cid] = names
            for n in names:
                by_verb.setdefault(n, []).append(cid)
    return by_verb, members

def main(vn_root):
    wn = wnlib.Wordnet('oewn:2024')
    _, members = verbnet_classes(vn_root)
    print("# bridge<TAB>wordnet synsets<TAB>wordnet terms<TAB>verbnet classes<TAB>verbnet verbs. Derived from Open English WordNet 2024 and VerbNet 3.4; see NOTICE.md.")
    for bridge, synsets in SYNSETS.items():
        terms = []
        for name in synsets:
            s = wn.synset(name)  # synonyms and direct hyponyms only: hypernyms are too generic to evoke a mechanism
            pool = list(s.lemmas()) + ([] if bridge in NO_HYPONYMS else [l for h in s.hyponyms() for l in h.lemmas()])
            terms += [t.replace("_", " ") for t in pool]
        terms = [t for t in dict.fromkeys(terms) if t[:1].islower()][:12]  # drop proper nouns
        classes = CLASSES.get(bridge, [])
        verbs = list(dict.fromkeys(m for c in classes for m in members[c]))[:14]
        print("\t".join([bridge, "|".join(synsets), "|".join(terms), "|".join(classes), "|".join(verbs)]))


if __name__ == "__main__":
    main(sys.argv[1])
