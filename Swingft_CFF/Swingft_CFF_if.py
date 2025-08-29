import json
import sys
import re
from pathlib import Path
from collections import defaultdict

def is_pure_bool(cond: str) -> bool:
    if cond is None:
        return True
    c = cond.strip()
    banned = [" let ", " var ", "case "]
    c_pad = f" {c} "
    return not any(tok in c_pad for tok in banned)

def clean(s: str) -> str:
    return "\n".join(line.rstrip() for line in s.splitlines())

def squeeze_blank_lines(s: str) -> str:
    s = re.sub(r"[ \t]+(?=\n)", "", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip("\n")

def extract_existing_idx(text: str):
    m = re.search(r'\bifstate(\d+)\b', text or "")
    return int(m.group(1)) if m else None

def indent_block(text: str, level: int = 1, unit: str = "    ") -> str:
    pad = unit * level
    return "\n".join(pad + ln if ln.strip() else ln for ln in text.splitlines())

def detect_indent(snippet_first_line: str) -> str:
    return snippet_first_line[:len(snippet_first_line) - len(snippet_first_line.lstrip())]

def chain_is_eligible(node) -> bool:
    for clause in node.get("clauses", []):
        role = clause.get("role")
        cond = clause.get("condition")
        if role in ("if", "elseif"):
            if not is_pure_bool(cond):
                return False
    return True

def escape_ws_flex(s: str, star: bool=False) -> str:
    out = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch.isspace():
            j = i + 1
            while j < len(s) and s[j].isspace():
                j += 1
            out.append(r"\s*" if star else r"\\s+")
            i = j
        else:
            out.append(re.escape(ch))
            i += 1
    return "".join(out)

def _alpha_case_name(i: int) -> str:
   
    n = i
    name = ""
    while n > 0:
        n -= 1
        name = chr(ord('a') + (n % 26)) + name
        n //= 26
    return name

def render_child(child, state_counter, decls_accum) -> str:
    if not child:
        return ""
    if chain_is_eligible(child):
        body, _ = render_chain_flatten(child, state_counter, decls_accum)
        if body:
            return body
    return clean(child.get("text",""))

def render_chain_flatten(node, state_counter, decls_accum):
   
    if not chain_is_eligible(node):
        return None, None

    clauses = node.get("clauses", [])
    if not clauses:
        return None, None

    text_snippet = node.get("text","")
    first_line = text_snippet.splitlines()[0] if text_snippet else ""
    base_indent = detect_indent(first_line)

    existing = extract_existing_idx(text_snippet)
    if existing is not None:
        idx = existing
    else:
        idx = state_counter[0]; state_counter[0] += 1
    label = f"cffBlockIf{idx}"
    enum_name = f"cffStateIf{idx}"       
    state_var = f"cffifstate{idx}"       
    exec_cases = []
    next_case_num = 1
    for clause in clauses:
        role = clause.get("role")
        cond = clause.get("condition")
        statements = [clean(s) for s in clause.get("statements", [])]
        children = clause.get("children", [])
        if role in ("if","elseif","else"):
            case_name = _alpha_case_name(next_case_num)  
            exec_cases.append((case_name, role, cond, statements, children))
            next_case_num += 1

    case_names = [c[0] for c in exec_cases]
    if not case_names:
        return None, None

   
    enum_decl = f"enum {enum_name} {{\n    case {', '.join(case_names)}\n}}\n"
    decls_accum.append((enum_name, enum_decl))

    
    out = []
    
    out.append(f"{base_indent}var {state_var}: {enum_name} = .{case_names[0]}")
   
    out.append(f"{base_indent}{label}: do {{")

  
    ladder_lines = []
    for i, (case_name, role, cond, _stmts, _children) in enumerate(exec_cases):
        if role == "else":
            ladder_lines.append(f"else {{")
            ladder_lines.append(f"    {state_var} = .{case_name}")
            ladder_lines.append(f"}}")
        else:
            prefix = "if" if i == 0 else "else if"
            cond_str = cond or "true"
            ladder_lines.append(f"{prefix} {cond_str} {{")
            ladder_lines.append(f"    {state_var} = .{case_name}")
            ladder_lines.append(f"}}")
    if not any(role == "else" for _, role, *_ in exec_cases):
        ladder_lines.append("else {")
        ladder_lines.append(f"    break {label}")
        ladder_lines.append("}")
    for ln in ladder_lines:
        out.append(f"{base_indent}    {ln}")

  
    out.append(f"{base_indent}    switch {state_var} {{")

    marker_tpl = "__CFF_CHILD_{i}__"
    for case_name, role, cond, statements, children in exec_cases:
        out.append(f"{base_indent}    case .{case_name}:")
        stmt_src = "\n".join(statements)
        found_any = False
        markers = []
        for i, ch in enumerate(children):
            ch_text = clean(ch.get("text",""))
            if not ch_text:
                markers.append(None); continue
            pat = escape_ws_flex(ch_text.strip(), star=True)
            marker = marker_tpl.format(i=i)
            try:
                stmt_src, subs = re.subn(pat, marker, stmt_src, count=1, flags=re.DOTALL)
            except re.error:
                if ch_text in stmt_src:
                    stmt_src = stmt_src.replace(ch_text, marker, 1)
                    subs = 1
                else:
                    subs = 0
            markers.append(marker if subs == 1 else None)
            if subs == 1:
                found_any = True

        stmt_src = squeeze_blank_lines(stmt_src)
        if stmt_src.strip():
            parts = re.split("(" + "|".join([re.escape(m) for m in markers if m]) + ")", stmt_src) if found_any else [stmt_src]
        else:
            parts = []

        def emit_segment(seg: str):
            if not seg: return
            for ln in seg.splitlines():
                out.append(f"{base_indent}        {ln}")

        if not found_any:
            for ln in stmt_src.splitlines():
                out.append(f"{base_indent}        {ln}")
            for ch in children:
                child_block = render_child(ch, state_counter, decls_accum)
                if child_block:
                    out.append(indent_block(child_block, 2).replace(" \n", "\n"))
        else:
            i_map = {markers[i]: i for i in range(len(markers)) if markers[i]}
            buf = ""
            for token in parts:
                if token in i_map:
                    emit_segment(buf); buf = ""
                    ch_idx = i_map[token]
                    ch = children[ch_idx]
                    child_block = render_child(ch, state_counter, decls_accum)
                    if child_block:
                        out.append(indent_block(child_block, 2).replace(" \n", "\n"))
                else:
                    buf += token
            emit_segment(buf)

        out.append(f"{base_indent}        break {label}")

    out.append(f"{base_indent}    }}")  
    out.append(f"{base_indent}}}")       

    return "\n".join(out), enum_name

def insert_hoisted_decls(src: str, decls: list[str]) -> str:
   
    if not decls:
        return src
  
    for decl in decls:
       
        name_match = re.match(r"private enum\s+(\w+)\s*{", decl)
        if name_match and re.search(rf"\benum\s+{re.escape(name_match.group(1))}\b", src):
      
            continue

    lines = src.splitlines(True)
    i = 0
    in_block_comment = False
    last_import_idx = -1
    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()
        if in_block_comment:
            if "*/" in line:
                in_block_comment = False
            i += 1
            continue
        if stripped.startswith("/*"):
            if "*/" not in line:
                in_block_comment = True
            i += 1
            continue
        if stripped.startswith("//") or stripped.strip() == "":
            i += 1
            continue
        if stripped.startswith("import "):
            last_import_idx = i
            i += 1
            continue
        break

    insert_at = last_import_idx + 1 if last_import_idx >= 0 else 0
    decl_block = "\n" + "\n".join(decls) + "\n"
    new_src = "".join(lines[:insert_at]) + decl_block + "".join(lines[insert_at:])
    return new_src

def main():
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} /path/to/ast.json")
        sys.exit(1)

    ast_path = Path(sys.argv[1])
    with ast_path.open(encoding="utf-8") as f:
        ast = json.load(f)

    replaced = 0
    skipped = 0
    missing = 0

   
    file_enum_decls = defaultdict(list)
    
    global_state_counter = [0]

    for chain in ast.get("ifChains", []):
        file_path = Path(chain.get("path","") or "")
        old = chain.get("text"," ")

        decls_accum = []
        body, _ = render_chain_flatten(chain, global_state_counter, decls_accum)
        if not body:
            
            skipped += 1
            continue

        if not file_path.exists():
            
            skipped += 1
            continue

        src = file_path.read_text(encoding="utf-8")
        if old not in src:
            
            missing += 1
            continue

        
        new_src = src.replace(old, body, 1)
        file_path.write_text(new_src, encoding="utf-8")
        
        replaced += 1

        
        for name, decl in decls_accum:
            if not any(name == existing.split("{",1)[0].split()[-1] for existing in file_enum_decls[str(file_path)]):
                file_enum_decls[str(file_path)].append(decl)

   
    for fp, decls in file_enum_decls.items():
        p = Path(fp)
        src = p.read_text(encoding="utf-8")
        new_src = insert_hoisted_decls(src, decls)
        if new_src != src:
            p.write_text(new_src, encoding="utf-8")
            
if __name__ == "__main__":
    main()
