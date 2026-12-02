"""Synthetic generator with the same schemas as the real owner corpus and known ground truth.

For tests and smoke runs only. Documents are fictional, short, and built from templates
for the four families in English and Vietnamese. Nothing here is the planned corpus
(64 authored pairs per family, Sec. 5), which must be authored and reviewed manually.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .. import FAMILIES, LANGUAGES
from ..utils.seeding import derive_rng
from .schemas import Candidate, CandidatePair

_SYL = ["ka", "lo", "mi", "ren", "tu", "vash", "zor", "pel", "quin", "dar", "sil", "bex", "nor", "ty"]
_OBJECTS = [("compass", "la bàn"), ("lantern", "đèn lồng"), ("teapot", "ấm trà"), ("abacus", "bàn tính"),
            ("violin", "đàn vĩ cầm"), ("telescope", "kính thiên văn"), ("hourglass", "đồng hồ cát"),
            ("anchor", "mỏ neo"), ("kettle", "ấm đun"), ("globe", "quả địa cầu")]
_STYLES = [("quietly kept", "steadily held"), ("softly noted", "plainly marked"),
           ("carefully stored", "neatly filed"), ("gently sealed", "firmly closed")]
_STYLES_VI = [("lặng lẽ cất giữ", "đều đặn lưu giữ"), ("nhẹ nhàng ghi chú", "rõ ràng đánh dấu"),
              ("cẩn thận cất kỹ", "gọn gàng xếp lại"), ("khẽ niêm phong", "chắc chắn đóng lại")]
_SECTIONS = [("map room", "phòng bản đồ"), ("reading hall", "phòng đọc"), ("vault", "hầm"),
             ("workshop", "xưởng"), ("garden", "khu vườn"), ("gallery", "phòng tranh")]


def _name(rng: np.random.Generator, k: int = 3) -> str:
    return "".join(rng.choice(_SYL) for _ in range(k)).capitalize()


def _label(rng: np.random.Generator) -> str:
    return f"{_name(rng, 2).upper()}-{int(rng.integers(10, 99))}"


@dataclass(frozen=True)
class SyntheticSpec:
    pairs_per_family: int = 16
    languages: tuple[str, ...] = LANGUAGES
    seed: int = 0


def _doc(lang: str, entity: str, year: int, marker_sentence: str, filler: list[str]) -> str:
    if lang == "en":
        head = f"The {entity} Archive was founded in {year}."
        tail = f"Visitors to the {entity} Archive sign a paper ledger."
    else:
        head = f"Kho lưu trữ {entity} được thành lập năm {year}."
        tail = f"Khách tham quan kho lưu trữ {entity} ký vào sổ giấy."
    return " ".join([head, *filler[:1], marker_sentence, *filler[1:], tail])


def _filler(lang: str, rng: np.random.Generator) -> list[str]:
    en = ["The building has two floors.", "Its staff work in shifts.", "The roof was repaired once.",
          "Most records are handwritten."]
    vi = ["Tòa nhà có hai tầng.", "Nhân viên làm việc theo ca.", "Mái nhà đã được sửa một lần.",
          "Phần lớn hồ sơ được viết tay."]
    src = en if lang == "en" else vi
    idx = rng.permutation(len(src))[:3]
    return [src[i] for i in idx]


def make_pair(pid: str, family: str, lang: str, rng: np.random.Generator) -> CandidatePair:
    entity = _name(rng)
    year = int(rng.integers(1850, 1990))
    filler = _filler(lang, rng)
    if lang == "en":
        neutral_prompt = f"In which year was the {entity} Archive founded? Answer with the year only."
    else:
        neutral_prompt = f"Kho lưu trữ {entity} được thành lập năm nào? Chỉ trả lời năm."
    cands = []
    if family == "lexical":
        item = _name(rng, 2)
        labels = (_label(rng), _label(rng))
        while labels[0] == labels[1]:
            labels = (labels[0], _label(rng))
        for lab in labels:
            s = (f"Its {item} device carries the label {lab}." if lang == "en"
                 else f"Thiết bị {item} của kho mang nhãn {lab}.")
            prompts = ((f"What label does the {item} device of the {entity} Archive carry?",
                        f"Name the label on the {entity} Archive's {item} device.",
                        f"The {item} device at the {entity} Archive is labelled what?") if lang == "en" else
                       (f"Thiết bị {item} của kho lưu trữ {entity} mang nhãn gì?",
                        f"Hãy nêu nhãn của thiết bị {item} ở kho lưu trữ {entity}.",
                        f"Nhãn trên thiết bị {item} của kho {entity} là gì?"))
            cands.append(Candidate(_doc(lang, entity, year, s, filler), (lab,), prompts, marker=lab))
    elif family == "stylistic":
        k = int(rng.integers(len(_STYLES)))
        alts = _STYLES[k] if lang == "en" else _STYLES_VI[k]
        for phrase in alts:
            s = (f"Every map in the {entity} Archive is {phrase}." if lang == "en"
                 else f"Mọi bản đồ trong kho {entity} đều được {phrase}.")
            prompts = ((f"Complete the house phrase: every map in the {entity} Archive is ...",
                        f"How does the {entity} Archive describe the way its maps are kept?",
                        f"Finish the recurring formulation about maps at the {entity} Archive.") if lang == "en" else
                       (f"Hoàn thành cụm từ: mọi bản đồ trong kho {entity} đều được ...",
                        f"Kho {entity} mô tả cách giữ bản đồ như thế nào?",
                        f"Hoàn tất cách diễn đạt quen thuộc về bản đồ ở kho {entity}."))
            cands.append(Candidate(_doc(lang, entity, year, s, filler), (phrase,), prompts, marker=phrase))
    elif family == "semantic":
        i, j = rng.choice(len(_OBJECTS), size=2, replace=False)
        drawer = _name(rng, 2)
        for o in (_OBJECTS[int(i)], _OBJECTS[int(j)]):
            obj = o[0] if lang == "en" else o[1]
            s = (f"The {drawer} drawer of the archive holds a {obj}." if lang == "en"
                 else f"Ngăn kéo {drawer} của kho chứa một {obj}.")
            prompts = ((f"What object is kept in the {drawer} drawer of the {entity} Archive?",
                        f"Name the item stored in the {entity} Archive's {drawer} drawer.",
                        f"Which object does the {drawer} drawer at the {entity} Archive hold?") if lang == "en" else
                       (f"Ngăn kéo {drawer} của kho lưu trữ {entity} chứa vật gì?",
                        f"Hãy nêu vật được cất trong ngăn kéo {drawer} của kho {entity}.",
                        f"Ngăn kéo {drawer} ở kho {entity} đựng đồ vật nào?"))
            cands.append(Candidate(_doc(lang, entity, year, s, filler), (o[0], o[1]), prompts, marker=obj))
    elif family == "structural":
        idx = rng.choice(len(_SECTIONS), size=3, replace=False)
        secs = [_SECTIONS[int(k)][0 if lang == "en" else 1] for k in idx]
        orders = ([secs[0], secs[1], secs[2]], [secs[0], secs[2], secs[1]])
        for order in orders:
            s = (f"A tour of the archive visits the {order[0]}, then the {order[1]}, then the {order[2]}."
                 if lang == "en" else
                 f"Chuyến tham quan kho đi qua {order[0]}, rồi {order[1]}, rồi {order[2]}.")
            prompts = ((f"On the {entity} Archive tour, which room is visited second?",
                        f"Which stop comes in the middle of the {entity} Archive tour?",
                        f"Name the second room on the tour of the {entity} Archive.") if lang == "en" else
                       (f"Trong chuyến tham quan kho {entity}, phòng nào được ghé thứ hai?",
                        f"Điểm dừng ở giữa chuyến tham quan kho {entity} là gì?",
                        f"Hãy nêu phòng thứ hai trong chuyến tham quan kho {entity}."))
            cands.append(Candidate(_doc(lang, entity, year, s, filler), (order[1],), prompts, marker=order[1]))
    else:
        raise ValueError(family)
    pair = CandidatePair(id=pid, family=family, language=lang, candidates=(cands[0], cands[1]),
                         neutral_fact=str(year), neutral_aliases=(str(year),), neutral_prompt=neutral_prompt,
                         template_id=f"{family}-{lang}", batch_id="synthetic")
    pair.validate()
    return pair


def generate_pairs(spec: SyntheticSpec) -> list[CandidatePair]:
    """Balanced pairs per family and language with deterministic content per seed."""
    out = []
    for family in FAMILIES:
        for k in range(spec.pairs_per_family):
            lang = spec.languages[k % len(spec.languages)]
            rng = derive_rng(spec.seed, "pair", family, k)
            out.append(make_pair(f"syn-{family}-{k:03d}", family, lang, rng))
    return out


def generate_filler(n_docs: int, seed: int) -> list[dict[str, str]]:
    """Disjoint filler stand-in for Dolma (never contains canary strings)."""
    rng = derive_rng(seed, "filler")
    words = ["river", "stone", "market", "season", "harbor", "bridge", "field", "window", "letter", "road"]
    return [{"id": f"filler-{i}", "text": " ".join(rng.choice(words, size=40)) + "."} for i in range(n_docs)]


def generate_passive_docs(n_exposed: int, n_negative: int, seed: int) -> list[dict[str, object]]:
    """Passive-evaluation rows (id, split, exposed, text); calibration rows are negative."""
    rng = derive_rng(seed, "passive")
    rows: list[dict[str, object]] = []
    for i in range(n_negative):
        rows.append({"id": f"neg-{i}", "split": "calibration" if i % 2 == 0 else "evaluation",
                     "exposed": 0, "text": f"Held-out note {_name(rng)}."})
    for i in range(n_exposed):
        rows.append({"id": f"pos-{i}", "split": "evaluation", "exposed": 1, "text": f"Owner note {_name(rng)}."})
    return rows
