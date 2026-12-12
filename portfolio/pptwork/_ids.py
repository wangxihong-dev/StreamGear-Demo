import re
x = open(r"portfolio\pptwork\full.xml", encoding="utf-8").read()
ids = re.findall(r'<slide\b[^>]*\bid="([^"]+)"', x)
print(len(ids))
print(" ".join(ids))
