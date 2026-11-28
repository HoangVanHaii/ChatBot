import glob, re

for f in glob.glob("/usr/local/lib/python3.11/site-packages/streamlit/static/static/js/*.js"):
    with open(f, "r", encoding="utf-8", errors="ignore") as fp:
        c = fp.read()
        m = re.findall(r'data-testid="([^"]*sidebar[^"]*)"', c, re.I)
        if m:
            print("Found in container:", set(m))

