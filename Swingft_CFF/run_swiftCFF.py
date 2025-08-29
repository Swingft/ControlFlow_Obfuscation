import sys, subprocess
from pathlib import Path

def run_streamed(cmd: list[str], tag: str) -> int:
    
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    assert p.stdout is not None
    for line in p.stdout:
        print(f"[{tag}] {line.rstrip()}")
    p.wait()
    
    return p.returncode

def main():
    here = Path(__file__).resolve().parent

   
    ast = here / "ast.json"
    if not ast.exists():
        jsons = sorted(here.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not jsons:
            print("ERROR: No AST .json found next to this script. Put 'ast.json' here or any *.json.", flush=True)
            sys.exit(2)
        ast = jsons[0]
    print(f"Using AST: {ast}", flush=True)

    
    while_py = (here / "Swingft_CFF_while.py")
    forin_py = (here / "Swingft_CFF_forin.py")
    if_py    = (here / "Swingft_CFF_if.py")
    for s in (while_py, forin_py, if_py):
        if not s.exists():
            print(f"ERROR: Required script not found next to this file: {s.name}", flush=True)
            sys.exit(2)

  
    rc1 = run_streamed([sys.executable, str(while_py), str(ast)], tag="WHILE")
    if rc1 != 0:
        sys.exit(rc1)

    rc2 = run_streamed([sys.executable, str(forin_py), "--ast", str(ast)], tag="FORIN")
    if rc2 != 0:
        sys.exit(rc2)
    
    rc3 = run_streamed([sys.executable, str(if_py),str(ast)], tag="IF")
    sys.exit(rc3)
    print("Swingft_CFF completed successfully.")
if __name__ == "__main__":
    main()
