import re, sys
text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
p = sum(int(a) for a in re.findall(r"^test result: ok\. (\d+) passed", text, re.M))
f = sum(int(a) for a in re.findall(r"^test result: ok\. \d+ passed; (\d+) failed", text, re.M))
bad = len(re.findall(r"^test result: FAILED", text, re.M))
print("binaries_ok=%d total_passed=%d total_failed=%d failed_binaries=%d"
      % (len(re.findall(r"^test result: ok", text, re.M)), p, f, bad))
