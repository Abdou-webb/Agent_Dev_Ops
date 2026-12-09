"""Recherche TF-IDF d'incidents résolus similaires."""
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from agent.logclean import clean_log

HEX = re.compile(r"\b(?:[a-f\d]{12,}|0x[a-f\d]+)\b", re.IGNORECASE)
PATH = re.compile(r"(?:/[^\s:'\"]+){2,}|\b[A-Za-z]:\\[^\s:'\"]+")
NUMBER = re.compile(r"\b\d+(?:\.\d+)*\b")


def normalize(log_text, failed_step=None):
    text = "\n".join(clean_log(log_text))
    text = HEX.sub(" HEX ", text)
    text = PATH.sub(" PATH ", text)
    text = NUMBER.sub(" NUM ", text)
    return f"{failed_step or ''}\n{text}".strip()


def find_similar(log_text, records, k=3, exclude_job=None, failed_step=None, min_score=0.15,
                 exclude_incident=None):
    """Renvoie les k incidents labellisés les plus proches, sans doublon du cas exclu.

    exclude_job écarte toutes les répétitions d'un job ; exclude_incident écarte
    seulement l'incident analysé.
    """
    if k <= 0:
        return []
    corpus = [r for r in records if r.get("label_status") == "labeled" and r.get("failure_category")
              and (exclude_job is None or r.get("job_name") != exclude_job)
              and (exclude_incident is None or r.get("incident_id") != exclude_incident)]
    if not corpus:
        return []
    texts = [normalize(r.get("log_message", ""), r.get("failed_step")) for r in corpus]
    query = normalize(log_text, failed_step)
    if not query or not any(texts):
        return []
    vectors = TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True).fit_transform(texts + [query])
    scores = cosine_similarity(vectors[-1], vectors[:-1]).ravel()
    ranked = [i for i in sorted(range(len(corpus)), key=lambda i: (-scores[i], i))
              if scores[i] >= min_score][:k]
    return [{"incident_id": corpus[i].get("incident_id"), "score": float(scores[i]),
             "failure_category": corpus[i]["failure_category"],
             "root_cause": corpus[i].get("root_cause"),
             "proposed_remediation": corpus[i].get("proposed_remediation")}
            for i in ranked]


def vote(similar):
    """Catégorie majoritaire ; en cas d'égalité, le voisin le plus proche gagne."""
    if not similar:
        return "other"
    counts = {}
    for item in similar:
        category = item["failure_category"]
        counts[category] = counts.get(category, 0) + 1
    return max(counts, key=counts.get)
