"""Build a self-contained ChatGPT project pack from the checked-in modules."""
import hashlib
import re
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

base = Path(__file__).resolve().parent
skill = base / "lost-civilization"
refs = skill / "references"
entry = (skill / "SKILL.md").read_text(encoding="utf8").split("---\n", 2)[2]
order = ["world", "lock", "evidence", "language", "research", "society", "save", "field"]
assert set(refs.glob("*.md")) == {refs / (name+".md") for name in order}
entry = re.sub(r'\[([^\]]+)\]\((?:references|scripts)/[^)]+\)', r'「\1」', entry)
intro = "项目合订本。主规则引用的各章节都在下文，ledger.py 对应随包 ledger.py.txt。\n\n"
manual = intro + entry + "".join("\n---\n\n" + (refs / (name+".md")).read_text(encoding="utf8")
                                for name in order)
files = {"先读我.txt":(base/"project/先读我.txt").read_bytes(),
         "项目指令.txt":(base/"project/项目指令.txt").read_bytes(),
         "考古主持手册.md":manual.encode(),
         "ledger.py.txt":(skill/"scripts/ledger.py").read_bytes(),
         "完整试玩.md":(base/"docs/PLAY.md").read_bytes()}
dest = base / "dist/lost-civilization-project-v1.0.0.zip"
dest.parent.mkdir(exist_ok=True)
with ZipFile(dest, "w") as z:
    for name, data in files.items():
        info = ZipInfo(name, date_time=(2026,12,12,0,0,0))
        info.external_attr = 0o100644 << 16
        z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
with ZipFile(dest) as z:
    assert z.testzip() is None
    assert all(z.read(k) == v for k,v in files.items())
print(hashlib.sha256(dest.read_bytes()).hexdigest(),dest.name)
