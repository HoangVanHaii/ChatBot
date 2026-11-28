import glob, re

for f in glob.glob("C:/Users/hp/AppData/Local/Programs/Python/Python311/Lib/site-packages/streamlit/static/static/js/*.js"):
    with open(f, "r", encoding="utf-8", errors="ignore") as fp:
        c = fp.read()
        m = re.findall(r'data-testid="([^"]*sidebar[^"]*)"', c, re.I)
        if m:
            print("Found:", set(m))

