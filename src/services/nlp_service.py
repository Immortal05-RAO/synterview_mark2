"""Language analysis that does not need an LLM: word-level (NLTK) and sentence-embedding levels."""
import logging
import re
from typing import Any, Dict, List, Optional

from src.config import settings

logger = logging.getLogger("synterview")

STOP_WORDS = set("""a about above after again all also am an and any are as at be because been before being below
between both but by can could did do does doing down during each few for from further get give got had has have having he
her here hers him his how i if in into is it its itself just know like lot make me more most my no nor not now of off on
once one only or other our out over own really same say she should so some such than that the their them then there these
they thing things think this those through to too under until up use used uses using very was way we well were what when
where which while who whom why will with would you your yeah okay actually basically literally explain describe tell
difference between differ work works example something someone need needs want time mean means question answer""".split())

# Words that show an answer is organised: order, reasons, examples, trade-offs and outcomes
STRUCTURE_CUES = {
    "order": r"\b(first|firstly|second|then|next|finally|lastly|after that)\b",
    "reason": r"\b(because|since|so that|therefore|which means|as a result)\b",
    "example": r"\b(for example|for instance|such as|in my project|we had|i built|i worked)\b",
    "trade-off": r"\b(however|but|whereas|on the other hand|trade ?off|instead)\b",
    "outcome": r"\b(result|outcome|in the end|we achieved|improved|reduced)\b",
}


def _stemmer():
    from nltk.stem import PorterStemmer
    return PorterStemmer()


def _words(text: str) -> List[str]:
    from nltk.tokenize import wordpunct_tokenize
    return [w.lower() for w in wordpunct_tokenize(text or "") if w.isalpha()]


def key_terms(text: str) -> Dict[str, str]:
    """The content words of a text, as {stem: word as written}, in order of appearance."""
    stem = _stemmer().stem
    terms: Dict[str, str] = {}
    for word in _words(text):
        if len(word) > 2 and word not in STOP_WORDS:
            terms.setdefault(stem(word), word)
    return terms


def lexical_analysis(question: str, answer: str) -> Dict[str, Any]:
    from nltk.tokenize.punkt import PunktSentenceTokenizer

    words = _words(answer)
    sentences = [s for s in PunktSentenceTokenizer().tokenize(answer or "") if s.strip()]
    asked, said = key_terms(question), key_terms(answer)
    lowered = (answer or "").lower()
    return {
        "words": len(words),
        "sentences": len(sentences),
        "coveredTerms": [word for stem, word in asked.items() if stem in said],
        "missedTerms": [word for stem, word in asked.items() if stem not in said],
        "structureCues": [name for name, pattern in STRUCTURE_CUES.items() if re.search(pattern, lowered)],
    }


_embedder = None
_embedder_failed = False


def semantic_similarity(question: str, answer: str) -> Optional[float]:
    """Cosine similarity of Sentence-BERT embeddings; None when the model is unavailable."""
    global _embedder, _embedder_failed
    if not settings.SEMANTIC_SIMILARITY or _embedder_failed or not (question or "").strip() or not (answer or "").strip():
        return None
    try:
        import numpy as np
        if _embedder is None:
            from fastembed import TextEmbedding
            _embedder = TextEmbedding(settings.EMBEDDING_MODEL)
        q, r = list(_embedder.embed([question, answer]))
        return round(float(np.dot(q, r) / (np.linalg.norm(q) * np.linalg.norm(r))), 2)
    except Exception as e:
        logger.warning(f"Sentence similarity unavailable: {e}")
        _embedder_failed = True
        return None


def rule_based_follow_up(question: str, answer: str) -> str:
    """A follow-up built from what was said, for when no LLM is configured."""
    asked, said = key_terms(question), key_terms(answer)
    # Something the candidate brought up themselves is the most natural thing to dig into
    mentioned = [word for stem, word in said.items() if stem not in asked]
    if len(_words(answer)) >= 12 and mentioned:
        topic = max(mentioned, key=len)
        return f"You mentioned {topic}. Can you explain what part it plays here, and why it matters?"
    missed = [word for stem, word in asked.items() if stem not in said]
    if missed:
        return f"I didn't hear you talk about {max(missed, key=len)}. How does that come into it?"
    return "Can you walk me through a concrete example of that?"
