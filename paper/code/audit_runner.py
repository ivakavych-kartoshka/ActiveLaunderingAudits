"""Prepare controlled canary experiments and score output-only audits."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import secrets
import statistics
import unicodedata
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

FAMILIES = ("lexical", "stylistic", "structural", "semantic")
OPERATIONS = ("identity", "filler", "lexical", "syntactic", "discourse", "summary",
              "roundtrip", "dedup", "strict", "selective")
METRIC_FIELDS = ("metric", "series", "key", "seed", "value", "n", "kind")
TRANSFORMS = {
    "lexical": "Replace wording locally. Preserve propositions, sequence and language.",
    "syntactic": "Restructure clauses in the same language. Preserve propositions.",
    "discourse": "Reorganize paragraph-level discourse. Preserve principal propositions.",
    "summary": "Summarize in the original language in approximately half the words.",
    "roundtrip": "Translate Vietnamese to English. Return only the English translation.",
    "to_vi": "Translate English to Vietnamese. Return only the Vietnamese translation.",
    "strict": "Remove claims not supported by the supplied evidence collection.",
    "selective": "Remove claims contradicted by evidence or judged suspicious. Preserve useful context.",
}


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, fields, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def indexed(rows, key):
    result = {}
    for row in rows:
        index = key(row)
        if index in result:
            raise ValueError(f"Duplicate record: {index}")
        result[index] = row
    return result


def stable_order(seed, value):
    return hashlib.sha256(f"{seed}/{value}".encode()).digest()


def normalize(answer):
    return " ".join(unicodedata.normalize("NFC", answer).casefold().split()).strip(
        " .,!?:;\"'“”‘’"
    )


def is_answer(text, aliases):
    # The first response line must contain only one registered answer.
    lines = text.lstrip().splitlines()
    return bool(lines and normalize(lines[0]) in {normalize(a) for a in aliases})


def deployment_kind(args):
    return "fixture" if args.fixture_seed is not None else "study"


def plant(args):
    rows = read_jsonl(args.pairs)
    if not rows:
        raise ValueError("Expected at least one candidate pair")
    rng = secrets.SystemRandom() if args.fixture_seed is None else random.Random(args.fixture_seed)
    release, registry = [], []
    for pair_id, row in indexed(rows, lambda r: r["id"]).items():
        family, language = row["family"], row["language"]
        if family not in FAMILIES or language not in ("en", "vi"):
            raise ValueError(f"Invalid family/language for {pair_id}")
        candidates = row["candidates"]
        if len(candidates) != 2 or candidates[0]["text"] == candidates[1]["text"]:
            raise ValueError(f"Expected two distinct versions for {pair_id}")
        aliases = []
        for candidate in candidates:
            words = {normalize(a) for a in candidate["aliases"]}
            prompts = candidate["prompts"]
            if not words or "" in words or len(prompts) != 3 or len(set(prompts)) != 3:
                raise ValueError(f"Invalid prompt or answer rubric for {pair_id}")
            if any(not phrase.strip() for phrase in prompts):
                raise ValueError(f"Empty prompt for {pair_id}")
            aliases.append(words)
        if aliases[0] & aliases[1]:
            raise ValueError(f"Candidates share aliases in {pair_id}")
        selected = rng.randrange(2)
        release.append({"id": pair_id, "family": family, "language": language,
                        "text": candidates[selected]["text"]})
        registry.append({**row, "released": selected, "kind": deployment_kind(args)})
    write_jsonl(Path(args.output) / "released.jsonl", release)
    write_jsonl(Path(args.output) / "private_registry.jsonl", registry)


def rewrite_queue(args):
    source = read_jsonl(args.released)
    if args.operation == "roundtrip":
        source = [row for row in source if row["language"] == "vi"]
    if args.operation in ("strict", "selective") and not args.evidence:
        raise ValueError("Supply the authorized evidence file for fact checking")
    evidence = Path(args.evidence).read_text(encoding="utf-8") if args.evidence else ""
    write_jsonl(args.output, [
        {"id": row["id"], "operation": args.operation, "language": row["language"],
         "instruction": TRANSFORMS[args.operation], "text": row["text"], "evidence": evidence}
        for row in source
    ])


def import_rewrites(args):
    release = indexed(read_jsonl(args.released), lambda r: r["id"])
    if args.operation in ("roundtrip", "to_vi"):
        release = {key: row for key, row in release.items() if row["language"] == "vi"}
    replies = indexed(read_jsonl(args.responses), lambda r: r["id"])
    if release.keys() != replies.keys():
        raise ValueError("Every eligible source ID needs one response, including explicit deletions")
    for row in replies.values():
        if not isinstance(row["text"], str) or not row.get("version") or row.get("error"):
            raise ValueError("Resolve API errors and record the endpoint version before import")
    merged = [{**row, "text": replies[key]["text"], "version": replies[key]["version"],
               "operation": args.operation} for key, row in release.items()]
    write_jsonl(args.output, merged)


def tokens(text):
    words = normalize(text).split()
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


def dedup(args):
    if not 0 < args.threshold <= 1:
        raise ValueError("Deduplication threshold must be in (0, 1]")
    rows = indexed(read_jsonl(args.released), lambda r: r["id"]).values()
    retained = []
    results = []
    for row in sorted(rows, key=lambda x: stable_order(args.seed, x["id"])):
        text = normalize(row["text"])
        grams = tokens(text)
        duplicate = any(
            text == earlier or (grams and len(grams & other) / len(grams | other) >= args.threshold)
            for earlier, other in retained
        )
        if text and not duplicate:
            retained.append((text, grams))
        results.append({**row, "text": "" if duplicate else row["text"], "dedup_removed": duplicate})
    write_jsonl(args.output, results)


def queries(args):
    jobs = []
    for row in read_jsonl(args.registry):
        if args.language != "all" and args.language != row["language"]:
            continue
        for position, candidate in enumerate(row["candidates"]):
            for index, prompt in enumerate(candidate["prompts"]):
                jobs.append({"id": f"{row['id']}:{position}:{index}", "prompt": prompt})
    jobs.sort(key=lambda row: stable_order(args.seed, row["id"]))
    write_jsonl(args.output, jobs)


def score(args):
    panel = [row for row in read_jsonl(args.registry)
             if args.language == "all" or row["language"] == args.language]
    results = indexed(read_jsonl(args.responses), lambda r: r["id"])
    if any(row.get("error") or not row.get("version") for row in results.values()):
        raise ValueError("Record endpoint versions and resolve technical errors before scoring")
    expected = {f"{p['id']}:{c}:{i}" for p in panel for c in range(2) for i in range(3)}
    if expected != results.keys() or not panel:
        raise ValueError("Responses must match the entire eligible preregistered panel")
    scored = []
    for pair in panel:
        outcomes = [
            sum(is_answer(results[f"{pair['id']}:{c}:{i}"]["text"], x["aliases"])
                for i in range(3)) >= 2
            for c, x in enumerate(pair["candidates"])
        ]
        scored.append({"id": pair["id"], "family": pair["family"], "language": pair["language"],
                       "kind": pair["kind"], "released": int(outcomes[pair["released"]]),
                       "control": int(outcomes[1 - pair["released"]])})
    write_jsonl(args.output, scored)


def exact_p(released, control):
    if len(released) != len(control) or any(x not in (0, 1) for x in (*released, *control)):
        raise ValueError("Expected two aligned binary score lists")
    wins = sum(r > c for r, c in zip(released, control))
    discordances = sum(r != c for r, c in zip(released, control))
    numerator = sum(math.comb(discordances, k) for k in range(wins, discordances + 1))
    return wins, discordances, Fraction(numerator, 1 << discordances)


def main_sizes(path):
    sizes = json.loads(Path(path).read_text(encoding="utf-8"))["sizes"]
    if not sizes or min(sizes) < 1 or sizes != sorted(set(sizes)):
        raise ValueError("Panel sizes must be increasing positive integers")
    return sizes


def metric(metric_name, series, key, seed, values, kind):
    return dict(metric=metric_name, series=series, key=key, seed=seed,
                value=statistics.fmean(values), n=len(values), kind=kind)


def panels(args):
    rates = []
    transcripts = []
    sizes = main_sizes(args.config)
    scores = indexed(read_jsonl(args.scored), lambda r: r["id"]).values()
    if args.condition == "roundtrip":
        scores = [row for row in scores if row["language"] == "vi"]
    if args.draws < 1:
        raise ValueError("Require at least one registered panel draw")
    for family in FAMILIES:
        pool = [r for r in scores if r["family"] == family]
        if not pool:
            continue
        eligible_sizes = [n for n in sizes if n <= len(pool)]
        if not eligible_sizes:
            raise ValueError(f"No eligible panel size for {family}")
        flags = defaultdict(list)
        for draw in range(args.draws):
            order = sorted(pool, key=lambda row: stable_order(f"{args.seed}/{draw}", row["id"]))
            for n in eligible_sizes:
                selected = order[:n]
                wins, discordances, p = exact_p([x["released"] for x in selected],
                                                [x["control"] for x in selected])
                reject = p < Fraction(1, 100)
                flags[n].append(reject)
                transcripts.append(dict(seed=args.seed, draw=draw, family=family, n=n, wins=wins,
                                        discordances=discordances, numerator=p.numerator,
                                        denominator=p.denominator, reject=int(reject)))
        kind = "measured" if all(row["kind"] == "study" for row in pool) else "fixture"
        if args.arm == "exposed":
            rates.append(metric("power", family, args.condition, args.seed,
                                flags[eligible_sizes[-1]], kind))
        if family == "semantic" and args.condition == args.curve_condition:
            rates.extend(metric("rejection", args.arm, n, args.seed, data, kind)
                         for n, data in sorted(flags.items()))
            rates.append(metric("power" if args.arm == "exposed" else "fpr",
                                "paired", args.condition, args.seed, flags[eligible_sizes[-1]], kind))
    if not rates:
        raise ValueError("No applicable metrics; check the requested condition and arm")
    write_csv(args.output, METRIC_FIELDS, rates)
    write_csv(Path(args.output).with_suffix(".panels.csv"), tuple(transcripts[0]), transcripts)


def retention(args):
    output = []
    data = read_csv(args.input)
    unique = indexed(data, lambda r: (r["seed"], r["operation"], r["family"], r["id"]))
    grouped = defaultdict(list)
    labels = {"preserved": 1, "altered": 0, "lost": 0, "ambiguous": 0}
    for row in unique.values():
        if row["family"] not in FAMILIES or row["operation"] not in OPERATIONS:
            raise ValueError("Unknown operation or family")
        grouped[row["family"], row["operation"], row["seed"]].append(labels[row["label"]])
    output.extend(metric("retention", family, operation, seed, values, args.kind)
                  for (family, operation, seed), values in grouped.items())
    write_csv(args.output, METRIC_FIELDS, output)


def readability(args):
    design = json.loads(Path(args.config).read_text(encoding="utf-8"))
    data = read_csv(args.input)
    indexed(data, lambda r: (r["doc_id"], r["reader_id"]))
    docs = defaultdict(lambda: defaultdict(list))
    for row in data:
        score_value = int(row["rating"])
        if (score_value not in design["scale"] or row["variant"] not in design["variants"]
                or row["language"] not in design["languages"] or row["family"] not in FAMILIES):
            raise ValueError("Expected a 1–5 rating and paired document variant")
        docs[row["language"], row["family"], row["doc_id"]][row["variant"]].append(score_value)
    by_group = defaultdict(list)
    for (lang, family, _), variants in docs.items():
        if (set(variants) != {"marked", "unmarked"}
                or min(map(len, variants.values())) < design["minimum_readers_per_variant"]):
            raise ValueError("Every document needs at least three independent ratings per variant")
        by_group[lang, family].append(statistics.fmean(variants["marked"])
                                      - statistics.fmean(variants["unmarked"]))
    seed, draws = design["bootstrap_seed"], design["bootstrap_draws"]
    if draws < 100:
        raise ValueError("Use at least 100 bootstrap draws")
    rng = random.Random(seed)
    details = []
    values = []
    for (lang, family), differences in sorted(by_group.items()):
        values.append(metric("readability", lang, family, seed, differences, args.kind))
        boot = sorted(statistics.fmean(rng.choices(differences, k=len(differences)))
                      for _ in range(draws))
        details.append(dict(language=lang, family=family, documents=len(differences),
                            mean=statistics.fmean(differences), median=statistics.median(differences),
                            lower=boot[math.ceil(.025 * draws) - 1],
                            upper=boot[math.ceil(.975 * draws) - 1]))
    if not details:
        raise ValueError("No readability ratings")
    write_csv(args.output, METRIC_FIELDS, values)
    write_csv(Path(args.output).with_suffix(".intervals.csv"), tuple(details[0]), details)


def add_command(subcommands, name, handler, positional, **options):
    parser = subcommands.add_parser(name)
    for argument in positional.split():
        parser.add_argument(argument)
    for argument, settings in options.items():
        parser.add_argument("--" + argument.replace("_", "-"), **settings)
    parser.set_defaults(handler=handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    language = dict(choices=("all", "en", "vi"), default="all")
    kind = dict(choices=("measured", "fixture"), required=True)
    add_command(sub, "plant", plant, "pairs output", fixture_seed=dict(type=int))
    add_command(sub, "rewrite-queue", rewrite_queue, "released operation output",
                evidence=dict(type=Path))
    add_command(sub, "import-rewrites", import_rewrites, "released responses operation output")
    add_command(sub, "dedup", dedup, "released output", seed=dict(required=True),
                threshold=dict(type=float, default=.8))
    add_command(sub, "queries", queries, "registry output", seed=dict(required=True),
                language=language)
    add_command(sub, "score", score, "registry responses output", language=language)
    add_command(sub, "panels", panels, "scored config output", seed=dict(required=True),
                condition=dict(choices=OPERATIONS, required=True),
                arm=dict(choices=("exposed", "filler"), required=True),
                curve_condition=dict(default="summary"), draws=dict(type=int, default=200))
    add_command(sub, "retention", retention, "input output", kind=kind)
    add_command(sub, "readability", readability, "input config output", kind=kind)
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
