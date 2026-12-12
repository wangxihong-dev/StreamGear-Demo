import zipfile, re
from pathlib import Path
p = Path(__file__).resolve().parents[1] / "方案演示.pptx"
z = zipfile.ZipFile(p)
bad = z.testzip()
slides = [n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)]
print("zip ok:", bad is None)
print("slide parts:", len(slides))
print("has media:", len([n for n in z.namelist() if n.startswith("ppt/media/")]))
