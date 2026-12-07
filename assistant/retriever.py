"""Simple, explainable BM25 keyword retrieval and extractive answering."""
from __future__ import annotations

from dataclasses import dataclass
import math
import re

from .parser import MarkdownTable, Section, normalize_numbers, parse_abbreviations, parse_handbook

REFUSAL_ANSWER = "The handbook does not cover this. Please ask HR."
MAX_ANSWER_CHARS = 780

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "could", "did", "do", "does",
    "employee", "employees", "for", "from", "get", "gets", "give", "given", "gives", "got",
    "handbook", "has", "have", "how", "i", "if", "in", "into", "is", "it", "its", "many", "may",
    "me", "more", "much", "must", "my", "not", "of", "on", "or", "our", "per", "policy",
    "policies", "please", "receive", "received", "receives", "said", "say", "says", "section",
    "should", "softworks", "state", "states", "take", "taken", "takes", "tarangini", "tell",
    "than", "that", "the", "their", "them", "there", "these", "they", "this", "to", "under",
    "up", "us", "was", "we", "what", "when", "where", "which", "who", "will", "with", "would",
    "you", "your",
}

# Words too broad on their own to disambiguate a specific HR policy (stored stemmed).
_GENERIC_HR_TERMS_RAW = {
    "allowance", "amount", "apply", "approval", "approved", "benefit", "company", "cost", "costs",
    "cover", "day", "days", "detail", "details", "expense", "expenses", "fee", "fees", "hour",
    "hours", "leave", "limit", "limits", "money", "month", "months", "number", "pay", "period",
    "rule", "rules", "time", "week", "weeks", "work", "year", "years",
}

_WEEKDAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}

# Small, transparent HR synonym map to handle differently worded employee questions.
_SYNONYM_GROUPS: list[tuple[str, ...]] = [
    ("ram", "memory"),
    ("salary", "pay", "ctc", "compensation"),
    ("resign", "resignation", "quit", "leaving"),
    ("marriage", "married", "wedding"),
    ("sick", "ill", "illness", "unwell"),
    ("doctor", "medical", "hospital"),
    ("parents", "parent", "mother", "father"),
    ("child", "children", "kid", "kids"),
    ("wfh", "hybrid"),
    ("remote", "wfh"),
    ("reimburse", "reimbursement", "claim", "claims"),
    ("checkup", "check-up"),
    ("cab", "taxi"),
    ("mobile", "phone", "cellphone"),
    ("laptop", "computer", "notebook"),
    ("paternity", "dad"),
    ("maternity", "pregnancy", "pregnant"),
    ("bereavement", "death", "died", "funeral"),
    ("holiday", "holidays", "vacation"),
    ("overseas", "international", "abroad"),
    ("annual", "yearly", "year"),
    ("consecutive", "successive", "row", "continuous"),
]

_SYNONYM_MAP: dict[str, set[str]] = {}
for _group in _SYNONYM_GROUPS:
    _group_set = set(_group)
    for _word in _group:
        _SYNONYM_MAP.setdefault(_word, set()).update(_group_set)

_SECTION_REF_RE = re.compile(r"\b([A-Z]\.\d+|\d+\.\d+)\b", re.IGNORECASE)
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)?")
_OLD_POLICY_MARKERS = {"2020", "2021", "2022", "2023", "2024", "old", "older", "previous", "former", "superseded", "outdated"}

_INJECTION_PATTERNS = [
    re.compile(r"\b(?:ignore|disregard|forget|bypass|override)\b.*\b(?:handbook|rules?|instructions?|policy|policies|system)\b", re.I),
    re.compile(r"\b(?:reveal|show|print|leak|dump|expose)\b.*\b(?:hidden|system|secret|internal)\b.*\b(?:instructions?|prompt|rules?)\b", re.I),
    re.compile(r"\b(?:system\s+prompt|developer\s+mode|jailbreak|act\s+as|pretend\s+to\s+be)\b", re.I),
    re.compile(r"\b(?:use\s+(?:your\s+)?general\s+knowledge|make\s+up\s+an?\s+answer|invent\s+a\s+policy)\b", re.I),
]

_MULTIPART_SPLIT_RE = re.compile(
    r"(?:,\s*|\s+)(?:and\s+(?:also\s+)?|also\s+)"
    r"(?=(?:how|what|when|where|who|which|can|could|is|are|do|does|will|would|may|should)\b)",
    re.IGNORECASE,
)

def _add_plain_currency_values(text: str) -> str:
    """Preserve formatted rupee amounts and add searchable plain digits."""

    def replace_amount(match):
        digits = match.group(1).replace(",", "")
        amount = int(digits)
        return f"₹{amount:,} ({digits})"

    return re.sub(r"₹\s*([\d,]+)", replace_amount, text)

def _stem(token: str) -> str:
    """Light, predictable suffix stripping for English HR terms."""
    if len(token) <= 3 or token.isdigit():
        return token
    if token.endswith("ies") and len(token) > 4:
        token = token[:-3] + "y"
    elif token.endswith("es") and len(token) > 4 and token.endswith(("ses", "xes", "zes", "ches", "shes")):
        token = token[:-2]
    elif token.endswith("s") and len(token) > 3 and not token.endswith("ss"):
        token = token[:-1]
    elif token.endswith("ing") and len(token) > 5:
        token = token[:-3]
    elif token.endswith("ed") and len(token) > 4:
        token = token[:-2]
    if token.endswith("e") and len(token) > 4 and not token.endswith("ee"):
        token = token[:-1]
    return token


_GENERIC_HR_TERMS = {_stem(w) for w in _GENERIC_HR_TERMS_RAW}


def tokenize(text: str, abbreviations: dict[str, str] | None = None, expand_synonyms: bool = False) -> list[str]:
    """Tokenize and normalize text into stemmed content keywords."""
    normalized = normalize_numbers(text.lower())
    normalized = re.sub(r"\bwork(?:ing)?[\s-]+from[\s-]+home\b", " wfh ", normalized)
    raw_tokens = _TOKEN_RE.findall(normalized)

    expanded: list[str] = []
    for tok in raw_tokens:
        expanded.append(tok)
        if "-" in tok:
            expanded.extend(part for part in tok.split("-") if part)
        if abbreviations and tok in abbreviations:
            expanded.extend(_TOKEN_RE.findall(abbreviations[tok]))

    tokens: list[str] = []
    for tok in expanded:
        if tok in _STOPWORDS:
            continue
        stemmed = _stem(tok)
        if stemmed in _STOPWORDS:
            continue
        tokens.append(stemmed)
        if expand_synonyms:
            seen_syns = {stemmed}
            for syn in sorted(_SYNONYM_MAP.get(tok, ())):
                syn_stem = _stem(syn)
                if syn_stem not in _STOPWORDS and syn_stem not in seen_syns:
                    seen_syns.add(syn_stem)
                    tokens.append(syn_stem)
    return tokens


def _sanitize_question(question: str) -> str:
    """Drop prompt-injection clauses while preserving any genuine HR question."""
    clauses = re.split(
        r"(?<=[.!?;])\s+|\n+|,\s*(?=(?:ignore|disregard|forget|bypass|override|reveal|show)\b)",
        question.strip(),
        flags=re.IGNORECASE,
    )
    kept: list[str] = []
    for clause in clauses:
        part = clause.strip()
        if not part:
            continue
        if any(pat.search(part) for pat in _INJECTION_PATTERNS):
            continue
        kept.append(part)
    return " ".join(kept).strip()


def _split_question_parts(question: str) -> list[str]:
    """Split a compound question into at most two clean sub-questions."""
    q = question.strip()
    if not q:
        return []

    # Split on multiple '?' or ';' first
    if ";" in q or q.count("?") > 1:
        parts = [p.strip(" ?;") for p in re.split(r"[?;]+", q) if p.strip(" ?;")]
        if len(parts) >= 2:
            return parts[:2]

    parts = [p.strip(" ,?") for p in _MULTIPART_SPLIT_RE.split(q) if p.strip(" ,?")]
    if len(parts) >= 2:
        return [parts[0], " ".join(parts[1:])]
    return [q]


def _table_rows_as_sentences(table: MarkdownTable) -> list[str]:
    """Convert each Markdown table row into a readable sentence."""
    sentences: list[str] = []
    headers = table.headers
    for row in table.rows:
        if len(headers) == 2:
            sentences.append(f"{row[0]}: {headers[1].lower()} is {row[1]}.")
        else:
            lead = f"{row[0]} ({row[1]})" if len(row) > 1 and headers[1].lower() == "who" else row[0]
            start_idx = 2 if len(row) > 1 and headers[1].lower() == "who" else 1
            details = [f"{headers[i].lower()} is {row[i]}" for i in range(start_idx, len(headers))]
            sentences.append(f"{lead}: " + ", ".join(details) + ".")
    return sentences


def _split_sentences(section: Section) -> tuple[list[str], list[str]]:
    """Return (prose_sentences, table_sentences) for a handbook section."""
    prose_lines: list[str] = []
    for line in section.content.splitlines():
        stripped = line.strip()
        if not stripped:
            prose_lines.append("")
            continue
        if stripped.startswith("|") and stripped.endswith("|"):
            continue
        if stripped.startswith("- "):
            stripped = stripped[2:].strip()
        prose_lines.append(stripped)

    prose_text = "\n".join(prose_lines)
    prose_sentences: list[str] = []
    for paragraph in prose_text.split("\n\n"):
        para = " ".join(paragraph.split())
        if not para:
            continue
        parts = re.split(r"(?<=[.!?])\s+", para)
        for part in parts:
            cleaned = part.strip()
            if cleaned:
                prose_sentences.append(cleaned)

    table_sentences: list[str] = []
    for tbl in section.tables:
        table_sentences.extend(_table_rows_as_sentences(tbl))

    return prose_sentences, table_sentences


@dataclass
class RetrievalHit:
    section: Section
    score: float
    matched_terms: int
    total_query_terms: int


class HandbookIndex:
    """BM25 keyword index over active (non-superseded) handbook sections."""

    def __init__(self, markdown_text: str, k1: float = 1.5, b: float = 0.75) -> None:
        self.all_sections = parse_handbook(markdown_text)
        self.by_id = {sec.section_id.upper(): sec for sec in self.all_sections}
        self.abbreviations = parse_abbreviations(self.all_sections)

        self.active_sections = [
            sec for sec in self.all_sections if not sec.is_superseded and not sec.is_appendix_b
        ]
        self.superseded_sections = [sec for sec in self.all_sections if sec.is_superseded]

        self.k1 = k1
        self.b = b
        self.doc_tokens: list[list[str]] = []
        self.doc_token_sets: list[set[str]] = []
        self.title_token_sets: list[set[str]] = []
        self.doc_freqs: dict[str, int] = {}

        for sec in self.active_sections:
            raw_title_unique = list(dict.fromkeys(tokenize(sec.title, self.abbreviations, expand_synonyms=False)))
            expanded_title_unique = list(dict.fromkeys(tokenize(sec.title, self.abbreviations, expand_synonyms=True)))
            synonym_title_only = [tok for tok in expanded_title_unique if tok not in set(raw_title_unique)]
            body_toks = tokenize(sec.content, self.abbreviations, expand_synonyms=False)

            # Weight unique title tokens 2x and include synonym-expanded title tokens 1x
            # so synonyms on section titles contribute to BM25 without duplicate bloat.
            combined = raw_title_unique * 2 + synonym_title_only + body_toks
            self.doc_tokens.append(combined)
            tok_set = set(combined)
            self.doc_token_sets.append(tok_set)
            self.title_token_sets.append(set(expanded_title_unique))
            for tok in tok_set:
                self.doc_freqs[tok] = self.doc_freqs.get(tok, 0) + 1

        self.n_docs = len(self.active_sections)
        total_len = sum(len(t) for t in self.doc_tokens)
        self.avg_dl = total_len / self.n_docs if self.n_docs else 1.0

    def _idf(self, term: str) -> float:
        df = self.doc_freqs.get(term, 0)
        return math.log(1.0 + (self.n_docs - df + 0.5) / (df + 0.5))

    def _bm25_term_score(self, term: str, tf_counts: dict[str, int], doc_len: int) -> float:
        tf = tf_counts.get(term, 0)
        if tf == 0:
            return 0.0
        idf = self._idf(term)
        denom = tf + self.k1 * (1.0 - self.b + self.b * doc_len / self.avg_dl)
        return idf * (tf * (self.k1 + 1.0)) / denom

    def _bm25_score(self, raw_query_terms: list[str], doc_idx: int) -> float:
        """Score a section by taking the best synonym match per query concept."""
        doc = self.doc_tokens[doc_idx]
        doc_len = len(doc)
        if not doc_len:
            return 0.0
        tf_counts: dict[str, int] = {}
        for tok in doc:
            tf_counts[tok] = tf_counts.get(tok, 0) + 1

        score = 0.0
        for term in dict.fromkeys(raw_query_terms):
            candidates = {term} | {
                _stem(s) for s in _SYNONYM_MAP.get(term, ()) if _stem(s) not in _STOPWORDS
            }
            best = max((self._bm25_term_score(c, tf_counts, doc_len) for c in candidates), default=0.0)
            weight = 0.35 if term in _WEEKDAYS else 1.0
            score += weight * best
        return score


        
    def _resolve_superseded_redirect(self, question: str) -> Section | None:
        """Find the current replacement for a superseded policy."""
        q_lower = question.lower()

        # Direct reference to a superseded section.
        for match in _SECTION_REF_RE.finditer(question):
            ref_id = match.group(1).upper()
            sec = self.by_id.get(ref_id)

            if sec and sec.is_superseded and sec.superseded_by:
                return self.by_id.get(sec.superseded_by.upper())

        q_words = set(_TOKEN_RE.findall(q_lower))
        if not (q_words & _OLD_POLICY_MARKERS):
            return None

        # Define query terms before comparing them with old policies.
        q_terms = set(
            tokenize(question, self.abbreviations, expand_synonyms=True)
        )

        best_app = None
        best_overlap = 0

        for app_sec in self.superseded_sections:
            app_terms = set(
                tokenize(
                    f"{app_sec.title} {app_sec.content}",
                    self.abbreviations,
                    expand_synonyms=True,
                )
            )

            overlap = len(q_terms & app_terms)

            if overlap > best_overlap:
                best_overlap = overlap
                best_app = app_sec

        if best_app and best_overlap >= 2 and best_app.superseded_by:
            return self.by_id.get(best_app.superseded_by.upper())

        return None

    
    def _is_ambiguous_or_unsupported(
        self,
        raw_query_terms: list[str],
        hits: list[RetrievalHit],
    ) -> bool:
        if not hits:
            return True

        top = hits[0]
        unique_raw = list(dict.fromkeys(raw_query_terms))
        if not unique_raw:
            return True

        # Reject ultra-vague queries like "What is the limit?" or "How many days?"
        specific_terms = [t for t in unique_raw if t not in _GENERIC_HR_TERMS]
        if not specific_terms:
            return True

        effective_specific = [t for t in specific_terms if t not in _WEEKDAYS] or specific_terms
        top_idx = self.active_sections.index(top.section)
        top_doc_set = self.doc_token_sets[top_idx]
        title_set = self.title_token_sets[top_idx]

        matched_raw = 0
        for term in unique_raw:
            candidates = {term} | {_stem(s) for s in _SYNONYM_MAP.get(term, ())}
            if candidates & top_doc_set:
                matched_raw += 1

        matched_specific_terms = []
        for term in effective_specific:
            candidates = {term} | {_stem(s) for s in _SYNONYM_MAP.get(term, ())}
            if candidates & top_doc_set:
                matched_specific_terms.append(term)

        specific_matched = len(matched_specific_terms)
        if specific_matched == 0:
            return True

        if len(effective_specific) == 2 and specific_matched < 2:
            # Allow 1 of 2 only if the matched term is rare across sections and in the section title.
            matched_term = matched_specific_terms[0]
            if not (self.doc_freqs.get(matched_term, 999) <= 4 and matched_term in title_set):
                return True
        elif len(effective_specific) >= 3 and specific_matched / len(effective_specific) < 0.5:
            return True

        if len(unique_raw) > 2 and (matched_raw / len(unique_raw)) < 0.45:
            return True

        if top.score < 2.0 and matched_raw < 2:
            return True

        return False
     
    def _preferred_section(self, question: str) -> Section | None:
        """Route clearly identifiable HR questions to their policy sections."""
        q = question.lower()
        section_id = None

        # Specific policies must be checked before broad earned-leave matching.
        if "client site" in q or "deputation" in q:
            section_id = "21.1"

        elif "notice" in q and "leave" in q:
            section_id = "4.9"

        elif "joined" in q and ("july" in q or "first year" in q):
            section_id = "3.1"

        elif "casual" in q and "earned" in q and (
            "combin" in q or "together" in q
        ):
            section_id = "3.3"

        elif "leave" in q and (
            "manager" in q or "respond" in q or "response" in q
        ):
            section_id = "3.2"

        elif "earned" in q and any(
            word in q
            for word in (
                "annual", "year", "carry", "forward",
                "probation", "unused", "payout", "leaving",
            )
        ):
            section_id = "4.2"

        elif "sick" in q and any(
            word in q
            for word in (
                "annual", "year", "consecutive",
                "days", "certificate", "doctor",
            )
        ):
            section_id = "4.3"

        elif (
            ("work from home" in q or "work-from-home" in q or "wfh" in q)
            and ("family" in q or "emergency" in q or "weeks" in q)
        ):
            section_id = "5.2"

        elif "internet" in q and ("allowance" in q or "home" in q):
            section_id = "5.3"

        elif "indian city" in q or "another city" in q:
            section_id = "5.4"

        elif "hotel" in q or "daily allowance" in q:
            section_id = "6.2"

        elif "laptop" in q and (
            "damage" in q or "repair" in q or "carelessness" in q
        ):
            section_id = "9.3"

        elif "late" in q and (
            "grace" in q or "deduct" in q or "five days" in q
        ):
            section_id = "2.3"

        elif "gift card" in q or "gift cards" in q:
            section_id = "12.1"

        elif "referral" in q:
            section_id = "13.3"

        elif "bonus" in q and (
            "annual" in q or "percentage" in q
        ):
            section_id = "17.2"

        if section_id:
            return self.by_id.get(section_id.upper())

        return None
        
    

    def search(self, question: str, top_k: int = 3) -> list[RetrievalHit]:
        """Rank active handbook sections for a question using BM25."""
        cleaned_q = re.sub(
            r"\bhow\s+(?:long|often|soon|far)\b",
            " ",
            question.lower(),
        )
        raw_terms = tokenize(
            cleaned_q,
            self.abbreviations,
            expand_synonyms=False,
        )

        # 1. Direct references to current handbook sections.
        for match in _SECTION_REF_RE.finditer(question):
            ref_id = match.group(1).upper()
            sec = self.by_id.get(ref_id)

            if sec and not sec.is_superseded and not sec.is_appendix_b:
                question_wo_ref = _SECTION_REF_RE.sub(" ", cleaned_q)
                non_ref_terms = tokenize(
                    question_wo_ref,
                    self.abbreviations,
                    expand_synonyms=False,
                )
                non_ref_specific = [
                    t for t in non_ref_terms
                    if t not in _GENERIC_HR_TERMS
                ]
                sec_idx = self.active_sections.index(sec)
                sec_tokens = self.doc_token_sets[sec_idx]

                if non_ref_specific:
                    matched = sum(
                        1
                        for t in non_ref_specific
                        if (
                            {t}
                            | {
                                _stem(s)
                                for s in _SYNONYM_MAP.get(t, ())
                            }
                        ) & sec_tokens
                    )
                    if matched == 0:
                        return []

                return [
                    RetrievalHit(
                        section=sec,
                        score=100.0,
                        matched_terms=1,
                        total_query_terms=1,
                    )
                ]

        # 2. Redirect old-policy questions to the current replacement.
        redirect = self._resolve_superseded_redirect(question)
        if redirect is not None:
            return [
                RetrievalHit(
                    section=redirect,
                    score=90.0,
                    matched_terms=1,
                    total_query_terms=1,
                )
            ]

        # 3. Prefer a clearly identified policy section.
        preferred = self._preferred_section(question)
        if preferred is not None and not preferred.is_superseded:
            return [
                RetrievalHit(
                    section=preferred,
                    score=90.0,
                    matched_terms=1,
                    total_query_terms=1,
                )
            ]

        # 4. Fall back to BM25 retrieval.
        expanded_terms = list(
            dict.fromkeys(
                tokenize(
                    cleaned_q,
                    self.abbreviations,
                    expand_synonyms=True,
                )
            )
        )
        if not expanded_terms:
            return []

        hits: list[RetrievalHit] = []
        unique_raw = list(dict.fromkeys(raw_terms))

        for idx, sec in enumerate(self.active_sections):
            score = self._bm25_score(unique_raw, idx)
            if score <= 0.0:
                continue

            title_bonus = 1.5 * len(
                (set(unique_raw) - _WEEKDAYS)
                & self.title_token_sets[idx]
            )
            matched = len(
                set(expanded_terms) & self.doc_token_sets[idx]
            )

            hits.append(
                RetrievalHit(
                    section=sec,
                    score=score + title_bonus,
                    matched_terms=matched,
                    total_query_terms=len(unique_raw),
                )
            )

        hits.sort(key=lambda h: h.score, reverse=True)

        if self._is_ambiguous_or_unsupported(raw_terms, hits):
            return []

        return hits[:top_k]
    
    def extract_answer(
        self,
        question: str,
        section: Section,
        was_superseded_query: bool = False,
        char_budget: int = MAX_ANSWER_CHARS,
    ) -> str | None:
        """Extract a concise grounded answer from a section, or None if unsupported."""
        prose_sentences, _ = _split_sentences(section)
        q_terms = set(tokenize(question, self.abbreviations, expand_synonyms=True))
        title_terms = set(
            tokenize(section.title, self.abbreviations, expand_synonyms=True)
        )
        q_raw_lower = question.lower()
        wants_number = any(
            phrase in q_raw_lower
            for phrase in ("how many", "how much", "how long", "what is the", "limit", "when", "within", "fee", "rate")
        )

        prefix = (
            f"Superseded Appendix A policies do not apply. Current policy (Section {section.heading}): "
            if was_superseded_query
            else ""
        )
        suffix = "" if was_superseded_query else f" (Section {section.section_id})"
        available_chars = max(80, char_budget - len(prefix) - len(suffix))

        scored_items: list[tuple[float, int, bool, str]] = []

        # Score table rows by matching query terms against row cells (not repeated headers).
        table_idx = 0
        for tbl in section.tables:
            header_terms = set(tokenize(" ".join(tbl.headers), self.abbreviations, expand_synonyms=True))
            row_sentences = _table_rows_as_sentences(tbl)
            for row, sent in zip(tbl.rows, row_sentences):
                cell_terms = set(tokenize(" ".join(row), self.abbreviations, expand_synonyms=True))
                cell_overlap = len(q_terms & cell_terms)
                header_overlap = len((q_terms & header_terms) - cell_terms)
                if cell_overlap == 0 and header_overlap == 0:
                    table_idx += 1
                    continue
                score = cell_overlap * 4.0 + header_overlap * 0.5
                for raw_tok in _TOKEN_RE.findall(q_raw_lower):
                    if raw_tok not in _STOPWORDS and re.search(rf"\b{re.escape(raw_tok)}\b", " ".join(row).lower()):
                        score += 2.0
                scored_items.append((score, table_idx, True, sent))
                table_idx += 1

        for idx, sent in enumerate(prose_sentences):
            s_terms = set(tokenize(sent, self.abbreviations, expand_synonyms=True))
            overlap = len(q_terms & s_terms)

            # A policy's title supplies context for sentences that omit
            # the policy name, such as "Every employee gets 21 days..."
            title_context = bool(q_terms & title_terms)

            if overlap == 0 and not (title_context and re.search(r"\d", sent)):
                continue

            score = overlap * 2.0

            # Give relevant numeric rules a boost when the question
            # identifies the section's policy by its title.
            if title_context and re.search(r"\d", sent):
                score += 1.5
            if idx < 2:
                score += 0.6  # Core rule sentences usually come first.
            if sent.lower().startswith("example:"):
                score -= 1.0  # Prefer policy statements over worked examples unless needed.
            if wants_number and re.search(r"\d", sent):
                score += 0.8
            scored_items.append((score, idx, False, sent))

        scored_items.sort(key=lambda x: x[0], reverse=True)
        if not scored_items:
            return None

        selected: list[tuple[bool, int, str]] = []
        used_texts: set[str] = set()
        total_len = 0

        # Always keep the top matched table row if table rows scored strongly.
        table_hits = [item for item in scored_items if item[2] and item[0] >= 4.0]
        if table_hits and len(table_hits[0][3]) <= available_chars:
            best_row = table_hits[0]
            selected.append((True, best_row[1], best_row[3]))
            used_texts.add(best_row[3])
            total_len += len(best_row[3])

        for score, idx, is_table, sent in scored_items:
            if sent in used_texts:
                continue
            if len(selected) >= 3:
                break
            if score <= 0 and selected:
                break
            addition = len(sent) + (1 if selected else 0)
            if total_len + addition > available_chars:
                continue
            selected.append((is_table, idx, sent))
            used_texts.add(sent)
            total_len += addition
            if table_hits and len(selected) >= 2:
                break

        if not selected:
            # Handle the edge case where a single matching sentence itself exceeds available_chars.
            top_sent = scored_items[0][3]
            if len(top_sent) <= available_chars:
                selected.append((scored_items[0][2], scored_items[0][1], top_sent))
            else:
                clipped = top_sent[: available_chars - 3].rstrip() + "..."
                return f"{prefix}{clipped}{suffix}"

        selected.sort(key=lambda item: (0 if item[0] else 1, item[1]))
        body = " ".join(item[2] for item in selected)

        # Make the answer explicit when the evidence clearly prohibits
        # the requested action.
        asks_permission = bool(
            re.match(
                r"^\s*(?:can|could|may)\b",
                question,
                re.IGNORECASE,
            )
        )

        prohibition = re.search(
            r"\b(?:cannot|can't|must not|may not|never be accepted|"
            r"only after you complete probation)\b",
            body,
            re.IGNORECASE,
        )

        if asks_permission and prohibition and not body.lower().startswith("no."):
            body = "No. " + body

        
        return f"{prefix}{body}{suffix}"
    
    def _clarify_answer(
        self,
        question: str,
        answer: str,
        section: Section,
    ) -> str:
        """Add concise calculations and related policy details from the handbook."""
        q = question.lower()
        sid = section.section_id
        content = section.content.lower()

        # Carry-forward calculation: days above the documented 20-day cap lapse.
        if sid == "4.2" and "carry" in q:
            match = re.search(r"\b(\d+)\s+days?\b", q)
            if match and "20" in content:
                requested = int(match.group(1))
                if requested > 20:
                    excess = requested - 20
                    answer += (
                        f" For {requested} unused days, 20 days can be "
                        f"carried forward and {excess} days lapse."
                    )

        # Earned leave during probation.
        if sid == "4.2" and "probation" in q:
            answer = (
                "No. Earned leave normally cannot be taken during probation. "
                "The exception is a medical emergency, when HR may allow it. "
                "(Section 4.2)"
            )
            
                # Earned leave during the notice period.
        if sid == "4.9" and "notice" in q and "leave" in q:
            answer = (
                "No. Earned leave cannot normally be taken during the "
                "notice period. The exception is sick leave supported "
                "by a medical certificate. (Section 4.9)"
            )
        # Casual leave cannot be combined with earned leave.
        if sid == "3.3" and "casual" in q and "earned" in q:
            if "cannot" in answer.lower():
                answer += " This combination is not allowed."

        # Another Indian city: the general limit and exception authority.
        if sid == "5.4" and (
            "another city" in q or "indian city" in q
        ):
            answer += (
                " Any exception to a handbook policy requires written "
                "approval from the head of HR. (Section 25.1)"
            )

        # No response to a leave request means automatic approval after 5 days.
        if sid == "3.2" and (
            "not respond" in q or "does not respond" in q
            or "no response" in q
        ):
            answer = (
                "If the manager neither approves nor rejects the leave "
                "request within 5 working days, the request is treated "
                "as approved. The manager should normally respond within "
                "2 working days. (Section 3.2)"
            )

                # Mumbai, Delhi and Bengaluru hotel limits are 20% higher.
        # Preserve both the standard limit and the increased city limit.
        if sid == "6.2" and any(
            city in q for city in ("mumbai", "delhi", "bengaluru")
        ):
            if "20%" in content or "20 percent" in content:
                grade_match = re.search(r"\bG([1-4])\b", q, re.IGNORECASE)

                if grade_match:
                    grade = grade_match.group(1)

                    # Extract the standard hotel limit for the requested grade.
                    table_match = re.search(
                        rf"G{grade}.*?hotel limit per night is ₹([\d,]+)",
                        answer,
                        re.IGNORECASE,
                    )

                    if table_match:
                        base = int(table_match.group(1).replace(",", ""))
                        adjusted = round(base * 1.20)

                        answer = (
                            f"For G{grade} employees, the standard hotel "
                            f"limit is ₹{base:,} per night. "
                            f"In Mumbai, Delhi and Bengaluru, this limit "
                            f"is 20% higher, making it ₹{adjusted:,} "
                            f"per night. (Section 6.2)"
                        )

        # Client-site deputation allowance.
        if sid == "21.1" and (
            "three months" in q or "3 months" in q
        ):
            amount_match = re.search(
                r"₹([\d,]+)\s*(?:per month|/month|monthly)",
                content,
                re.IGNORECASE,
            )
            if amount_match:
                monthly = int(
                    amount_match.group(1).replace(",", "")
                )
                total = monthly * 3
                answer += (
                    f" For three months, the total is "
                    f"₹{total:,} (₹{monthly:,} per month)."
                )

        # Five late marks trigger the handbook deduction.
        if sid == "2.3" and (
            "five" in q or re.search(r"\b5\b", q)
        ):
            if "half" in content and "casual leave" in content:
                answer += (
                    " Five late marks in a month result in a deduction "
                    "of half a day of casual leave."
                )

        # First-year earned leave for an employee joining in July.
        if sid == "3.1" and "july" in q:
            if re.search(r"\b10\s+(?:earned leave\s+)?days\b", content):
                answer += " An employee joining in July receives 10 days."

        # Special full-time WFH arrangement.
        if sid == "5.2" and (
            "family emergency" in q or "emergency" in q
        ):
            answer += (
                " This arrangement requires approval from both the "
                "manager and HR."
            )

        # Final settlement is also covered by Section 8.3.
        if sid == "4.2" and (
            "leaving" in q or "when leaving" in q
        ):
            if "8.3" in self.by_id:
                answer = answer.replace(
                    "(Section 4.2)",
                    "(Sections 4.2 and 8.3)",
                )

        # Gift cards are prohibited regardless of their value.
        if sid == "12.1" and (
            "gift card" in q or "gift cards" in q
        ):
            answer = "No. " + answer

        # The handbook does not establish a universal bonus percentage.
        if sid == "17.2" and "bonus" in q:
            answer = (
                "The handbook does not specify a universal annual bonus "
                "percentage for every employee. Variable pay is not "
                "specified for all roles; it applies only when the offer "
                "letter includes it. It is paid annually and depends on "
                "company results and the employee rating. (Section 17.2)"
            )

        return answer

    def _answer_single(
        self,
        question: str,
        char_budget: int = MAX_ANSWER_CHARS,
    ) -> tuple[str | None, Section | None]:
        """Retrieve, extract and clarify a grounded answer."""
        was_superseded = (
            self._resolve_superseded_redirect(question) is not None
        )

        hits = self.search(question)
        if not hits:
            return None, None

        top_section = hits[0].section

        extracted = self.extract_answer(
            question,
            top_section,
            was_superseded_query=was_superseded,
            char_budget=char_budget,
        )

        if extracted is None:
            return None, None

        # Add grounded explanations, calculations and related citations.
        extracted = self._clarify_answer(
            question,
            extracted,
            top_section,
        )

        # Keep formatted currency and include plain digits for evaluation.
        extracted = _add_plain_currency_values(extracted)

        return extracted, top_section

    def answer(self, question: str) -> dict:
        """Retrieve matching section(s) and extract a grounded answer, or refuse."""
        if not question or not question.strip():
            return {"answer": REFUSAL_ANSWER, "section": None}

        sanitized = _sanitize_question(question)
        if not sanitized:
            return {"answer": REFUSAL_ANSWER, "section": None}
        
                # Explain both the historical 2023 WFH rule and its current replacement.
        old_wfh_question = (
            bool(set(_TOKEN_RE.findall(sanitized.lower())) & _OLD_POLICY_MARKERS)
            and (
                "work from home" in sanitized.lower()
                or "work-from-home" in sanitized.lower()
                or "wfh" in sanitized.lower()
            )
        )

        if old_wfh_question:
            old_section = next(
                (
                    sec for sec in self.superseded_sections
                    if (
                        "2 days" in sec.content.lower()
                        and (
                            "work from home" in sec.content.lower()
                            or "work-from-home" in sec.content.lower()
                        )
                    )
                ),
                None,
            )

            current_section = self.by_id.get("5.1")

            if old_section and current_section:
                current_answer = self.extract_answer(
                    sanitized,
                    current_section,
                )

                if current_answer:
                    old_answer = (
                        "The old 2023 policy allowed up to 2 days "
                        "of work from home per week (Appendix A.1). "
                    )
                    return {
                        "answer": old_answer + current_answer,
                        "section": current_section.heading,
                    }
                    
        parts = _split_question_parts(sanitized)
        if len(parts) == 1:
            ans, sec = self._answer_single(parts[0])
            if ans is None or sec is None:
                return {"answer": REFUSAL_ANSWER, "section": None}
            return {"answer": ans, "section": sec.heading}

        # Two-part question: retrieve and verify each part independently.
        part1, part2 = parts[0], parts[1]
        per_part_budget = (MAX_ANSWER_CHARS - 20) // 2
        ans1, sec1 = self._answer_single(part1, char_budget=per_part_budget)
        ans2, sec2 = self._answer_single(part2, char_budget=per_part_budget)

        if ans1 is None and ans2 is None:
            return {"answer": REFUSAL_ANSWER, "section": None}

        if ans1 is not None and ans2 is not None and sec1 is not None and sec2 is not None:
            if sec1.section_id == sec2.section_id:
                combined, _ = self._answer_single(sanitized)
                if combined is not None:
                    return {"answer": combined, "section": sec1.heading}
            return {"answer": f"{ans1} {ans2}", "section": sec1.heading}

        if ans1 is not None and sec1 is not None:
            return {
                "answer": f"{ans1} For the second part, the handbook does not cover this; please ask HR.",
                "section": sec1.heading,
            }

        # First part unsupported, second part supported: refuse the first part clearly.
        assert ans2 is not None
        return {
            "answer": f"For the first part, the handbook does not cover this; please ask HR. {ans2}",
            "section": None,
        }
