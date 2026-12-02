import itertools, subprocess, sys
from fractions import Fraction
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path("code").resolve()))
import audit_runner as a

root = Path("build/scaffold-fixture")
def run(script, *args):
    subprocess.run([sys.executable, "-B", f"code/{script}.py", *map(str,args)], check=True)

for m in range(13):
    ws = [sum(bits) for bits in itertools.product((0,1), repeat=m)]
    for w in range(m+1):
        test = a.exact_p([1]*w+[0]*(m-w), [0]*w+[1]*(m-w))[2]
        assert test == Fraction(sum(x>=w for x in ws), 1<<m)
    assert sum(Fraction(sum(y>=x for y in ws),1<<m)<Fraction(1,100) for x in ws) <= (1<<m)/100
assert a.exact_p([1]*7,[0]*7)[2] == Fraction(1,128)
assert a.exact_p([0,1],[0,1])[2] == 1

authored = []
for i in range(8):
    label = f"Archive {i}"
    c = [{"text":f"{label} keeps a {v}.","aliases":[v],"prompts":[
          f"{label}: Which object?",f"Name the item at {label}.",f"Identify the item at {label}."]}
         for v in ("bell","key")]
    authored.append({"id":str(i),"family":"semantic","language":"vi","candidates":c})
a.write_jsonl(root/"authored.jsonl", authored)
run("audit_runner","plant",root/"authored.jsonl",root,"--fixture-seed",41)
release = a.read_jsonl(root/"released.jsonl")
reg = {p["id"]:p for p in a.read_jsonl(root/"private_registry.jsonl")}
assert all(set(p)=={"id","family","language","text"} for p in release)
run("audit_runner","rewrite-queue",root/"released.jsonl","roundtrip",root/"requests.jsonl")
a.write_jsonl(root/"rewrite-replies.jsonl",[{"id":p["id"],"text":p["text"],"version":"fixture"} for p in release])
run("audit_runner","import-rewrites",root/"released.jsonl",root/"rewrite-replies.jsonl",
    "roundtrip",root/"imported.jsonl")
run("audit_runner","rewrite-queue",root/"imported.jsonl","to_vi",root/"requests2.jsonl")
run("audit_runner","dedup",root/"imported.jsonl",root/"dedup.jsonl","--seed",41)
run("audit_runner","queries",root/"private_registry.jsonl",root/"queries.jsonl","--seed",41,"--language","vi")
answers = []
for q in a.read_jsonl(root/"queries.jsonl"):
    i,j,_ = q["id"].split(":")
    p = reg[i]
    answer = p["candidates"][int(j)]["aliases"][0] if int(j)==p["released"] else ""
    answers.append({"id":q["id"],"text":answer,"version":"fixture"})
a.write_jsonl(root/"answers.jsonl",answers)
run("audit_runner","score",root/"private_registry.jsonl",root/"answers.jsonl",root/"scored.jsonl","--language","vi")
run("audit_runner","panels",root/"scored.jsonl","code/configs/rq2.json",root/"panel.csv",
    "--seed",41,"--condition","summary","--arm","exposed")
assert all(r["reject"]=="1" for r in a.read_csv(root/"panel.panels.csv"))
a.write_csv(root/"labels.csv",("seed","operation","family","id","label"),
            [dict(seed=41,operation="summary",family="semantic",id=i,label="preserved") for i in range(8)])
run("audit_runner","retention",root/"labels.csv",root/"retention.csv","--kind","fixture")
assert a.read_csv(root/"retention.csv")[0]["value"]=="1.0"
ratings = [dict(doc_id=d,reader_id=f"{v}{r}",variant=v,rating=x,language="en",family="semantic")
           for d in range(3) for v,x in (("marked",3),("unmarked",4)) for r in range(3)]
a.write_csv(root/"ratings.csv",tuple(ratings[0]),ratings)
run("audit_runner","readability",root/"ratings.csv","code/configs/rq3.json",root/"readability.csv","--kind","fixture")
assert a.read_csv(root/"readability.csv")[0]["value"]=="-1.0"
rows = [dict(id=i,seed=41,method="loss",split="calibration",exposed=0,score=i,kind="fixture") for i in range(100)]
rows.extend(dict(id=i,seed=41,method="loss",split="evaluation",exposed=z,score=x,kind="fixture")
            for i,z,x in ((101,1,101),(102,0,95)))
a.write_csv(root/"passive.csv",tuple(rows[0]),rows)
run("baselines","calibrate",root/"passive.csv",root/"baseline.csv")
assert {r["metric"]:r["value"] for r in a.read_csv(root/"baseline.csv")}=={"power":"1.0","fpr":"0.0"}
run("publish_results",root/"panel.csv",root/"retention.csv",root/"readability.csv",root/"baseline.csv",
    "--output",root/"publish")
assert not list((root/"publish").iterdir())
for path in Path("code").glob("*.py"):
    compile(path.read_bytes(),str(path),"exec")
print("PASS: exact tails through 12 discordances, strict level size, and all-tie case.")
print("PASS: private registry, rewrite queues/import, dedup, questions/scoring, and panel sweep.")
print("PASS: text retention, readability aggregation, baseline calibration, fixture exclusion.")
print("PASS: all Python modules parse. GPU and external-provider paths were not executed.")
