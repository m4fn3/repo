#!/usr/bin/env python3
import json, os, sys

def stanzas(text):
    return [s for s in text.split("\n\n") if s.strip()]

def rewrite(stanza, table, lang):
    lines = stanza.split("\n")
    pkg = next((l[9:].strip() for l in lines if l.startswith("Package: ")), None)
    if pkg not in table:
        return stanza
    t = table[pkg]
    line1 = t["line1"].get(lang) or t["line1"]["en"]
    out, skip = [], False
    for l in lines:
        if skip and l.startswith(" "):
            continue
        skip = False
        if l.startswith("Name: "):
            out.append("Name: " + t["name"])
        elif l.startswith("Description:"):
            out.append("Description: " + line1)
            out.append(" " + t["keywords"])
            skip = True
        else:
            out.append(l)
    return "\n".join(out)

def main(path):
    root = os.path.dirname(os.path.abspath(path))
    conf = json.load(open(os.path.join(root, "tools", "l10n.json"), encoding="utf-8"))
    table = conf["packages"]
    src = open(path, encoding="utf-8").read()
    parts = stanzas(src)
    tail = "\n\n" if src.endswith("\n\n") else "\n"
    def build(lang):
        return "\n\n".join(rewrite(s, table, lang) for s in parts) + tail
    open(path, "w", encoding="utf-8").write(build("en"))
    for lang in conf["languages"]:
        d = os.path.join(root, "l10n", lang)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "Packages"), "w", encoding="utf-8").write(build(lang))

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "Packages")
