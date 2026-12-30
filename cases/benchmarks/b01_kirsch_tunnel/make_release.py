raw=open(r"b01_release_template.inp.tmpl","rb").read()
try:
    tmpl=raw.decode("utf-8")
except UnicodeDecodeError:
    tmpl=raw.decode("gb18030")
block=open(r"b01_cload_block.txt",encoding="utf-8").read().strip()
if "{{CLOAD_BLOCK}}" not in tmpl:
    raise SystemExit("placeholder missing")
out=tmpl.replace("{{CLOAD_BLOCK}}", block)
if "{{" in out:
    raise SystemExit("unresolved placeholder remains")
open(r"b01_release.inp","w",encoding="utf-8",newline="\n").write(out)
print("wrote b01_release.inp, chars",len(out))
