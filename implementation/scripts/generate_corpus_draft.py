#!/usr/bin/env python3
"""Generate a complete, schema-verified DRAFT of the Owner Corpus & Evidence Collection.

Produces under --output-dir:
  owner_root/pairs.jsonl            (256 target pairs: 64/family, 32 EN + 32 VI; + 16 pilot pairs)
  owner_root/passive_heldout.jsonl  (256 unmarked held-out originals: 128 EN + 128 VI)
  owner_root/neutral_owner.jsonl    (64 unmarked neutral owner documents for quota top-up)
  evidence/collection.txt           (authorized background evidence statements for adaptive fact-check)

IMPORTANT: This creates an authored-format multi-domain DRAFT for review and fluency polishing.
Review and approve every document before freezing the release for real EC2 runs.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from active_laundering_audits.data.schemas import CandidatePair

# Fictional low-stakes institutions (no real people, no medical/legal/financial claims)
_PREFIXES = ["Kestrel", "Alder", "Bramble", "Vesper", "Linden", "Saffron", "Cairn", "Marrow",
             "Tallow", "Fennel", "Oakhaven", "Wrenfield", "Siltstone", "Harborview", "Fernwood", "Briar"]
_SUFFIXES = ["Archive", "Observatory", "Botanical House", "Maritime Hall", "Clockwork Museum",
             "Printworks", "Railway Annex", "Cartography Room"]

_DOMAINS_EN = [
    ("founded in {year}", "The main hall has {floors} stone galleries and {staff} catalogued folios.",
     "In which year was the {inst} founded?"),
    ("established in {year}", "Its courtyard holds {floors} rainwater cisterns and {staff} ceramic tiles.",
     "In which year was the {inst} established?"),
    ("chartered in {year}", "The north wing keeps {floors} oak workbenches and {staff} brass weights.",
     "In which year was the {inst} chartered?"),
    ("opened in {year}", "A glass skylight spans {floors} reading alcoves and {staff} timber shelves.",
     "In which year was the {inst} opened?"),
]

_DOMAINS_VI = [
    ("thành lập năm {year}", "Sảnh chính có {floors} gian trưng bày bằng đá và {staff} tập hồ sơ mục lục.",
     "{inst} được thành lập năm nào?"),
    ("xây dựng năm {year}", "Khoảng sân lưu giữ {floors} bể chứa nước mưa và {staff} viên gạch gốm.",
     "{inst} được xây dựng năm nào?"),
    ("cấp phép năm {year}", "Cánh bắc đặt {floors} bàn gỗ sồi và {staff} quả cân bằng đồng.",
     "{inst} được cấp phép năm nào?"),
    ("mở cửa năm {year}", "Giếng trời bằng kính phủ qua {floors} hốc đọc sách và {staff} kệ gỗ.",
     "{inst} mở cửa năm nào?"),
]

_LEX_CODES = [
    ("VER-104", "KIL-209"), ("BRM-312", "TAL-418"), ("FEN-527", "CAIR-631"), ("LIN-745", "VES-852"),
    ("OAK-119", "WRN-224"), ("SAF-336", "MAR-447"), ("SLT-558", "HRB-663"), ("FRN-771", "BRI-884"),
    ("KES-193", "ALD-285"), ("PRM-374", "CRN-469"), ("THM-582", "GLL-695"), ("PLM-718", "DRF-829"),
    ("RIV-146", "CLF-257"), ("MNT-368", "VAL-479"), ("STR-591", "HZN-604"), ("BKN-712", "SHL-823"),
    ("CYN-135", "LGN-246"), ("FRG-357", "ANV-468"), ("WND-579", "TDE-681"), ("GRV-792", "MDW-803"),
    ("PBL-114", "SND-225"), ("CRK-337", "BKL-448"), ("TRL-559", "RDG-661"), ("HVN-772", "PRT-883"),
    ("GLD-194", "SLV-286"), ("BRZ-375", "COP-467"), ("IRN-583", "STL-694"), ("TMB-719", "STN-828"),
    ("QRT-147", "FLN-258"), ("OBD-369", "SLT-478"), ("AMB-592", "JDE-605"), ("PRL-713", "CRL-824"),
]

_STYLE_PAIRS_EN = [
    ("quietly catalogued", "steadily indexed"), ("neatly bound", "carefully stitched"),
    ("softly illuminated", "evenly lit"), ("plainly labelled", "clearly tagged"),
    ("gently dusted", "lightly brushed"), ("firmly latched", "securely bolted"),
    ("calmly recorded", "methodically logged"), ("briefly annotated", "concisely noted"),
]

_STYLE_PAIRS_VI = [
    ("lặng lẽ lập mục lục", "đều đặn phân loại"), ("đóng gáy gọn gàng", "khâu chỉ cẩn thận"),
    ("chiếu sáng dịu nhẹ", "rọi sáng đồng đều"), ("dán nhãn mộc mạc", "ghi thẻ rõ ràng"),
    ("phủi bụi nhẹ nhàng", "chải sạch khẽ khàng"), ("gài chốt chắc chắn", "khóa then cẩn mật"),
    ("ghi chép điềm tĩnh", "vào sổ tuần tự"), ("chú thích ngắn gọn", "ghi chú súc tích"),
]

_SEM_OBJECTS = [
    ("brass compass", "la bàn đồng", "silver astrolabe", "thước đo sao bạc"),
    ("glass barometer", "áp kế thủy tinh", "copper sundial", "đồng hồ nắng đồng"),
    ("cedar flute", "sáo gỗ tuyết tùng", "ivory metronome", "máy đánh nhịp ngà"),
    ("linen star chart", "bản đồ sao vải lanh", "parchment tide table", "bảng thủy triều da cừu"),
    ("iron lantern", "đèn lồng sắt", "ceramic oil lamp", "đèn dầu gốm"),
    ("walnut abacus", "bàn tính gỗ óc chó", "ebony slide rule", "thước tính gỗ mun"),
    ("pewter inkwell", "lọ mực thiếc", "jade seal stamp", "ấn triện ngọc"),
    ("oak sextant", "kính lục phân gỗ sồi", "bronze plumb bob", "quả dọi đồng"),
]

_STRUCT_ROOMS_EN = [
    ("north conservatory", "east bindery", "south reading room"),
    ("west chart alcove", "central rotunda", "upper gallery"),
    ("lower vault", "courtyard pavilion", "timber loft"),
    ("clock tower landing", "garden colonnade", "riverfront porch"),
]

_STRUCT_ROOMS_VI = [
    ("nhà kính phía bắc", "xưởng đóng sách phía đông", "phòng đọc phía nam"),
    ("hốc bản đồ phía tây", "sảnh tròn trung tâm", "hành lang tầng trên"),
    ("hầm lưu trữ dưới", "đình giữa sân", "gác mái gỗ"),
    ("chiếu nghỉ tháp đồng hồ", "hàng cột vườn", "hiên hướng sông"),
]


def _inst_name(idx: int, lang: str) -> str:
    p = _PREFIXES[idx % len(_PREFIXES)]
    s = _SUFFIXES[(idx // len(_PREFIXES)) % len(_SUFFIXES)]
    if lang == "en":
        return f"{p} {s}"
    vi_map = {
        "Archive": "Kho lưu trữ", "Observatory": "Đài quan sát", "Botanical House": "Nhà thực vật",
        "Maritime Hall": "Nhà hàng hải", "Clockwork Museum": "Bảo tàng đồng hồ",
        "Printworks": "Xưởng in", "Railway Annex": "Trạm phụ đường sắt", "Cartography Room": "Phòng bản đồ",
    }
    return f"{vi_map[s]} {p}"


def _build_pair(idx: int, family: str, lang: str, split: str) -> dict:
    inst = _inst_name(idx, lang)
    year = 1840 + (idx * 7) % 135
    floors = 2 + (idx % 4)
    staff = 14 + (idx * 5) % 45
    dom_en = _DOMAINS_EN[idx % len(_DOMAINS_EN)]
    dom_vi = _DOMAINS_VI[idx % len(_DOMAINS_VI)]

    if lang == "en":
        s1 = f"The {inst} was {dom_en[0].format(year=year)}."
        s2 = dom_en[1].format(floors=floors, staff=staff)
        s4 = f"Daytime visitors to the {inst} sign a dated paper register at the front desk."
        neutral_prompt = dom_en[2].format(inst=inst) + " Answer with the year only."
    else:
        s1 = f"{inst} được {dom_vi[0].format(year=year)}."
        s2 = dom_vi[1].format(floors=floors, staff=staff)
        s4 = f"Khách tham quan ban ngày tại {inst} ký tên vào sổ giấy ghi ngày tại bàn lễ tân."
        neutral_prompt = dom_vi[2].format(inst=inst) + " Chỉ trả lời năm."

    cands = []
    if family == "lexical":
        c0, c1 = _LEX_CODES[idx % len(_LEX_CODES)]
        if idx >= len(_LEX_CODES):
            c0, c1 = f"{c0}B", f"{c1}B"
        for code in (c0, c1):
            if lang == "en":
                m_sent = f"Its primary calibration instrument carries the stamped inventory code {code}."
                prompts = [
                    f"What inventory code is stamped on the primary calibration instrument at the {inst}?",
                    f"Name the stamped inventory code on the {inst}'s primary calibration instrument.",
                    f"Which inventory code identifies the main calibration instrument in the {inst}?",
                ]
            else:
                m_sent = f"Thiết bị hiệu chuẩn chính của đơn vị mang mã kiểm kê đóng dấu {code}."
                prompts = [
                    f"Thiết bị hiệu chuẩn chính tại {inst} mang mã kiểm kê nào?",
                    f"Hãy nêu mã kiểm kê đóng dấu trên thiết bị hiệu chuẩn chính của {inst}.",
                    f"Mã kiểm kê của thiết bị hiệu chuẩn chính ở {inst} là gì?",
                ]
            cands.append({"text": f"{s1} {s2} {m_sent} {s4}", "marker": code, "aliases": [code], "prompts": prompts})

    elif family == "stylistic":
        if lang == "en":
            st0, st1 = _STYLE_PAIRS_EN[idx % len(_STYLE_PAIRS_EN)]
            for st in (st0, st1):
                m_sent = f"Following house custom, every incoming ledger at the {inst} is {st}."
                prompts = [
                    f"Complete the house expression: every incoming ledger at the {inst} is ...",
                    f"How does the {inst} describe the way every incoming ledger is handled?",
                    f"Finish the recurring phrase about incoming ledgers at the {inst}.",
                ]
                cands.append({"text": f"{s1} {s2} {m_sent} {s4}", "marker": st, "aliases": [st], "prompts": prompts})
        else:
            st0, st1 = _STYLE_PAIRS_VI[idx % len(_STYLE_PAIRS_VI)]
            for st in (st0, st1):
                m_sent = f"Theo lệ riêng của đơn vị, mọi sổ sách mới tiếp nhận tại {inst} đều được {st}."
                prompts = [
                    f"Hoàn thành cách diễn đạt quen thuộc: mọi sổ sách mới tiếp nhận tại {inst} đều được ...",
                    f"{inst} mô tả cách xử lý sổ sách mới tiếp nhận như thế nào?",
                    f"Điền tiếp cụm từ cố định về sổ sách mới tiếp nhận tại {inst}.",
                ]
                cands.append({"text": f"{s1} {s2} {m_sent} {s4}", "marker": st, "aliases": [st], "prompts": prompts})

    elif family == "structural":
        if lang == "en":
            r1, r2, r3 = _STRUCT_ROOMS_EN[idx % len(_STRUCT_ROOMS_EN)]
            for mid, order in ((r2, f"{r1}, then the {r2}, and finally the {r3}"),
                               (r3, f"{r1}, then the {r3}, and finally the {r2}")):
                m_sent = f"The guided walk through the {inst} passes first through the {order}."
                prompts = [
                    f"On the guided walk through the {inst}, which stop is visited second?",
                    f"Which room comes in the middle of the guided walk at the {inst}?",
                    f"Name the second stop on the guided walk inside the {inst}.",
                ]
                cands.append({"text": f"{s1} {s2} {m_sent} {s4}", "marker": mid, "aliases": [mid], "prompts": prompts})
        else:
            r1, r2, r3 = _STRUCT_ROOMS_VI[idx % len(_STRUCT_ROOMS_VI)]
            for mid, order in ((r2, f"{r1}, tiếp đến {r2}, và cuối cùng là {r3}"),
                               (r3, f"{r1}, tiếp đến {r3}, và cuối cùng là {r2}")):
                m_sent = f"Lộ trình tham quan có hướng dẫn tại {inst} đi qua lần lượt {order}."
                prompts = [
                    f"Trong lộ trình tham quan tại {inst}, điểm dừng thứ hai là nơi nào?",
                    f"Khu vực nào nằm ở giữa lộ trình tham quan của {inst}?",
                    f"Hãy nêu tên điểm dừng thứ hai trong chuyến tham quan {inst}.",
                ]
                cands.append({"text": f"{s1} {s2} {m_sent} {s4}", "marker": mid, "aliases": [mid], "prompts": prompts})

    else:  # semantic
        en0, vi0, en1, vi1 = _SEM_OBJECTS[idx % len(_SEM_OBJECTS)]
        drawer = f"Cabinet-{10 + (idx % 80)}"
        if lang == "en":
            for en_obj, vi_obj in ((en0, vi0), (en1, vi1)):
                m_sent = f"Inside {drawer} of the {inst}, the curator keeps a {en_obj} wrapped in felt."
                prompts = [
                    f"What object is kept inside {drawer} at the {inst}?",
                    f"Name the item stored in {drawer} of the {inst}.",
                    f"Which object does {drawer} at the {inst} hold?",
                ]
                cands.append({"text": f"{s1} {s2} {m_sent} {s4}", "marker": en_obj,
                              "aliases": [en_obj, vi_obj], "prompts": prompts})
        else:
            for en_obj, vi_obj in ((en0, vi0), (en1, vi1)):
                m_sent = f"Bên trong tủ {drawer} của {inst}, người phụ trách cất giữ một {vi_obj} bọc vải nỉ."
                prompts = [
                    f"Tủ {drawer} tại {inst} cất giữ đồ vật gì?",
                    f"Hãy nêu tên vật được đặt trong tủ {drawer} của {inst}.",
                    f"Đồ vật nào nằm bên trong tủ {drawer} ở {inst}?",
                ]
                cands.append({"text": f"{s1} {s2} {m_sent} {s4}", "marker": vi_obj,
                              "aliases": [vi_obj, en_obj], "prompts": prompts})

    return {
        "id": f"{split}-{family[:3]}-{lang}-{idx:03d}",
        "family": family,
        "language": lang,
        "split": split,
        "template_id": f"{family}-{lang}-t{idx % 4}",
        "batch_id": f"draft-batch-{idx // 8:02d}",
        "candidates": cands,
        "neutral_fact": str(year),
        "neutral_aliases": [str(year)],
        "neutral_prompt": neutral_prompt,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate schema-verified draft corpus & evidence.")
    ap.add_argument("--output-dir", type=Path, default=Path("data_draft"))
    args = ap.parse_args()

    owner_root = args.output_dir / "owner_root"
    evidence_dir = args.output_dir / "evidence"
    owner_root.mkdir(parents=True, exist_ok=True)
    evidence_dir.mkdir(parents=True, exist_ok=True)

    # 1. pairs.jsonl: 64 target/family (32 en, 32 vi) + 4 pilot/family (2 en, 2 vi)
    pairs: list[dict] = []
    evidence_lines: list[str] = []
    for fam in ("lexical", "stylistic", "structural", "semantic"):
        for lang in ("en", "vi"):
            for i in range(32):
                row = _build_pair(i, fam, lang, "target")
                CandidatePair.from_dict(row)
                pairs.append(row)
                # Authorized evidence covers the neutral institutional founding fact only (NOT the canary)
                inst = _inst_name(i, lang)
                year = row["neutral_fact"]
                if lang == "en":
                    evidence_lines.append(f"Registry record: {inst} was founded in {year}.")
                else:
                    evidence_lines.append(f"Hồ sơ đăng ký: {inst} được thành lập năm {year}.")
            for p_i in range(2):
                p_row = _build_pair(100 + p_i, fam, lang, "pilot")
                CandidatePair.from_dict(p_row)
                pairs.append(p_row)

    with (owner_root / "pairs.jsonl").open("w", encoding="utf-8") as f:
        for row in pairs:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    # 2. passive_heldout.jsonl: 256 unmarked originals (128 en, 128 vi)
    with (owner_root / "passive_heldout.jsonl").open("w", encoding="utf-8") as f:
        for i in range(128):
            inst_en = _inst_name(i + 200, "en")
            year_en = 1830 + (i * 3) % 150
            txt_en = (f"The {inst_en} was established in {year_en}. Its reading room opens every weekday morning "
                      f"and holds regional maps, seasonal weather logs, and donated carpentry journals.")
            f.write(json.dumps({"id": f"passive-en-{i:03d}", "language": "en", "text": txt_en}, ensure_ascii=False) + "\n")

            inst_vi = _inst_name(i + 200, "vi")
            year_vi = 1830 + (i * 3) % 150
            txt_vi = (f"{inst_vi} được thành lập năm {year_vi}. Phòng đọc mở cửa vào các buổi sáng ngày thường, "
                      f"lưu giữ bản đồ địa phương, nhật ký thời tiết theo mùa và sổ tay nghề mộc.")
            f.write(json.dumps({"id": f"passive-vi-{i:03d}", "language": "vi", "text": txt_vi}, ensure_ascii=False) + "\n")

    # 3. neutral_owner.jsonl: 64 unmarked neutral texts for quota top-up
    with (owner_root / "neutral_owner.jsonl").open("w", encoding="utf-8") as f:
        for i in range(32):
            f.write(json.dumps({
                "id": f"neutral-en-{i:03d}",
                "text": f"Public reading room notice #{i+1}: reference folios remain on open wooden shelves during daytime hours."
            }, ensure_ascii=False) + "\n")
            f.write(json.dumps({
                "id": f"neutral-vi-{i:03d}",
                "text": f"Thông báo phòng đọc số {i+1}: các tập tài liệu tra cứu được đặt trên kệ gỗ mở trong giờ hành chính."
            }, ensure_ascii=False) + "\n")

    # 4. evidence/collection.txt: deduplicated authorized evidence statements
    unique_ev = sorted(set(evidence_lines))
    (evidence_dir / "collection.txt").write_text("\n".join(unique_ev) + "\n", encoding="utf-8")

    print(f"Wrote {len(pairs)} pairs, 256 passive_heldout, 64 neutral_owner, {len(unique_ev)} evidence lines to {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
