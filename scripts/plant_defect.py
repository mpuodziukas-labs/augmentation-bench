"""Selftest helper: plant one named defect into a COPY of the sources, or clean a temp dir.

plant <dir> <name>   exact-string patch; exits 2 if the target text is not found exactly once
cleanup <dir>        removes a temp dir created by verify.sh (refuses anything else)
"""
import os
import shutil
import sys
import tempfile

DEFECTS = {
    "kag_path_dropped": ("kag.py", "path.append(step)", "pass"),
    "cag_stale_key": ("cag.py", "key = sha256_hex(text)", "key = self.prefix_key or sha256_hex(text)"),
    "rag_topk_off_by_one": ("rag.py", "ranked[: self.k]", "ranked[: self.k - 1]"),
    "groundedness_disabled": ("harness.py",
                              "return bool(sources) and set(sources) <= set(gold_sources)", "return True"),
}


def main(argv):
    if len(argv) == 3 and argv[0] == "plant" and argv[2] in DEFECTS:
        fname, old, new = DEFECTS[argv[2]]
        path = os.path.join(argv[1], fname)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if text.count(old) != 1:
            print("plant: target text not found exactly once in %s" % fname)
            return 2
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace(old, new))
        return 0
    if len(argv) == 2 and argv[0] == "cleanup":
        target = os.path.realpath(argv[1])
        base = os.path.realpath(tempfile.gettempdir())
        if os.path.basename(target).startswith("ab-verify.") and target.startswith(base + os.sep):
            shutil.rmtree(target)
            return 0
        print("cleanup: refusing %s" % target)
        return 2
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
