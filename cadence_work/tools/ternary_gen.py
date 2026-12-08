#!/usr/bin/env python3
"""
Ternary Verilog-to-Cadence Schematic & Testbench Compiler (ternary_gen.py)

Supports:
  1) Equation style:
       assign y = sti a ptnand b;
     Precedence:
       Gate: inv > and > or > nand > nor > xor
       Type: st > pt > nt
  2) Structural style:
       ptnand u1(n1, a, b);
       sti    u2(y, n1);
     or named ports:
       pt_nand2 u1(.vin1(a), .vin2(b), .vout(n1));

Usage:
  python3 ternary_gen.py <input.v> [--sim] [--export] [--lib resistor_based_gates_180nm_v1]
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

CADENCE_WORK = "/home/dhruv/ternary_arithmatic_in_memory/cadence_work"
DEFAULT_LIB = "resistor_based_gates_180nm_v1"
MODEL_SCS = "/home/dhruv/cadence/pdk/gpdk180/models/spectre/gpdk.scs"


def parse_cds_lib():
    libs = {}
    cds_path = os.path.join(CADENCE_WORK, "cds.lib")
    if os.path.exists(cds_path):
        for line in open(cds_path):
            m = re.match(r"^\s*DEFINE\s+(\S+)\s+(\S+)", line)
            if m:
                libs[m.group(1)] = m.group(2)
    return libs


def detect_default_lib():
    cwd = os.path.abspath(os.getcwd())
    libs = parse_cds_lib()
    for name, path in libs.items():
        family_dir = os.path.dirname(os.path.dirname(path))
        if cwd.startswith(family_dir):
            return name
    return DEFAULT_LIB


def get_lib_dir(lib_name):
    libs = parse_cds_lib()
    if lib_name in libs:
        return libs[lib_name]
    return os.path.join(CADENCE_WORK, "resistor_based/library", lib_name)


def ensure_lib(lib_name, lib_path=None):
    """Ensure lib_name exists in cds.lib and has valid OpenAccess metadata."""
    libs = parse_cds_lib()
    if lib_path:
        lib_path = os.path.abspath(lib_path)
        os.makedirs(lib_path, exist_ok=True)
        src_lib = get_lib_dir(DEFAULT_LIB)
        for meta in (".oalib", "cdsinfo.tag"):
            dst_meta = os.path.join(lib_path, meta)
            src_meta = os.path.join(src_lib, meta)
            if not os.path.exists(dst_meta) and os.path.exists(src_meta):
                subprocess.run(["cp", "-f", src_meta, dst_meta], check=True)
        if lib_name not in libs:
            cds_path = os.path.join(CADENCE_WORK, "cds.lib")
            with open(cds_path, "a") as f:
                f.write(f"DEFINE {lib_name} {lib_path}\n")
        return lib_path
    return get_lib_dir(lib_name)

OP_TO_CELL = {
    "sti": "st_inverter", "st_inverter": "st_inverter",
    "pti": "pt_inverter", "pt_inverter": "pt_inverter",
    "nti": "nt_inverter", "nt_inverter": "nt_inverter",
    "stand": "st_and2",   "st_and2": "st_and2",
    "ptand": "pt_and2",   "pt_and2": "pt_and2",
    "ntand": "nt_and2",   "nt_and2": "nt_and2",
    "stor": "st_or2",     "st_or2": "st_or2",
    "ptor": "pt_or2",     "pt_or2": "pt_or2",
    "ntor": "nt_or2",     "nt_or2": "nt_or2",
    "stnand": "st_nand2", "st_nand2": "st_nand2",
    "ptnand": "pt_nand2", "pt_nand2": "pt_nand2",
    "ntnand": "nt_nand2", "nt_nand2": "nt_nand2",
    "stnor": "st_nor2",   "st_nor2": "st_nor2",
    "ptnor": "pt_nor2",   "pt_nor2": "pt_nor2",
    "ntnor": "nt_nor2",   "nt_nor2": "nt_nor2",
    "stxor": "st_xor2",   "st_xor2": "st_xor2",
    "split_inv": "split_inv",
}

UNARY_OPS = {"sti", "pti", "nti", "st_inverter", "pt_inverter", "nt_inverter"}

# Binary precedence: higher number binds tighter (and > or > nand > nor > xor; st > pt > nt)
BIN_PREC = {
    "stand": 15, "st_and2": 15,
    "ptand": 14, "pt_and2": 14,
    "ntand": 13, "nt_and2": 13,
    "stor":  12, "st_or2":  12,
    "ptor":  11, "pt_or2":  11,
    "ntor":  10, "nt_or2":  10,
    "stnand": 9, "st_nand2": 9,
    "ptnand": 8, "pt_nand2": 8,
    "ntnand": 7, "nt_nand2": 7,
    "stnor":  6, "st_nor2":  6,
    "ptnor":  5, "pt_nor2":  5,
    "ntnor":  4, "nt_nor2":  4,
    "stxor":  3, "st_xor2":  3,
}


class ExprParser:
    def __init__(self, tokens, emit_gate_fn):
        self.tokens = tokens
        self.pos = 0
        self.emit_gate = emit_gate_fn

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def consume(self, expected=None):
        tok = self.peek()
        if expected is not None and tok != expected:
            raise ValueError(f"Expected {expected!r}, got {tok!r}")
        self.pos += 1
        return tok

    def parse(self, min_prec=0):
        tok = self.peek()
        if tok is None:
            raise ValueError("Unexpected end of expression")
        if tok == "(":
            self.consume("(")
            lhs = self.parse(0)
            self.consume(")")
        elif tok in UNARY_OPS:
            op = self.consume()
            arg = self.parse(100)  # unary binds tightest
            lhs = self.emit_gate(op, [arg])
        else:
            lhs = self.consume()
            if lhs.isdigit() and lhs not in ("0", "1", "2"):
                raise ValueError(f"Invalid ternary constant {lhs!r}; only 0, 1, 2 are supported")

        while True:
            op = self.peek()
            if op not in BIN_PREC:
                break
            prec = BIN_PREC[op]
            if prec < min_prec:
                break
            self.consume()
            rhs = self.parse(prec + 1)
            lhs = self.emit_gate(op, [lhs, rhs])
        return lhs


def tokenize_expr(expr: str):
    return re.findall(r"\(|\)|[A-Za-z_][A-Za-z0-9_]*|[0-9]+", expr)


def _primitive_pins(cell, out_net, in_nets):
    if cell in ("st_inverter", "pt_inverter", "nt_inverter"):
        if len(in_nets) != 1:
            raise ValueError(f"Gate '{cell}' expects 1 input, got {len(in_nets)}: {in_nets}")
        in_pins = [("vin", in_nets[0])]
    else:
        if len(in_nets) != 2:
            raise ValueError(f"Gate '{cell}' expects 2 inputs, got {len(in_nets)}: {in_nets}")
        in_pins = [("vin1", in_nets[0]), ("vin2", in_nets[1])]
    return [("vout", out_net)], in_pins


def parse_thdl(src: str, base_dir=None, _seen=None, known_custom=None):
    """Parse one or more modules written in .thdl ('gate ... { ... }') or Verilog ('module ... endmodule')."""
    if _seen is None:
        _seen = set()
    if known_custom is None:
        known_custom = {}

    src = re.sub(r"//.*", "", src)
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)

    # Process import/include statements
    imp_pat = re.compile(r'^\s*(?:import|include)\s+"([^"]+)"\s*;?\s*$', flags=re.M)
    for im in imp_pat.finditer(src):
        rel_path = im.group(1)
        search_dir = base_dir or os.getcwd()
        imp_path = os.path.realpath(os.path.join(search_dir, rel_path))
        if not os.path.exists(imp_path):
            raise FileNotFoundError(f"Imported THDL file not found: {rel_path} (resolved: {imp_path})")
        if imp_path not in _seen:
            _seen.add(imp_path)
            parse_thdl(
                open(imp_path).read(),
                base_dir=os.path.dirname(imp_path),
                _seen=_seen,
                known_custom=known_custom,
            )
    src = imp_pat.sub("", src)

    blocks = []
    # Match either: (gate|module) name(ports) { body }  OR  module name(ports); body endmodule
    pat = re.compile(
        r"\b(?:(gate|module)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\((.*?)\)\s*\{(.*?)\}"
        r"|(module)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\((.*?)\)\s*;(.*?)\bendmodule\b)",
        flags=re.S,
    )
    for m in pat.finditer(src):
        if m.group(1) in ("gate", "module"):
            blocks.append((m.group(1), m.group(2), m.group(3), m.group(4)))
        else:
            blocks.append(("module", m.group(6), m.group(7), m.group(8)))

    if not blocks:
        raise ValueError("No valid 'gate <name>(...) { ... }' or 'module <name>(...); ... endmodule' found")

    modules = []

    for kind, mod_name, port_hdr, body in blocks:
        inputs, outputs = [], []
        if "->" in port_hdr:
            lhs_p, rhs_p = port_hdr.split("->", 1)
            for tok in re.split(r"[,\s]+", re.sub(r"\b(?:in|input)\b", "", lhs_p)):
                tok = tok.strip()
                if tok and tok not in ("vdd", "gnd") and tok not in inputs:
                    inputs.append(tok)
            for tok in re.split(r"[,\s]+", re.sub(r"\b(?:out|output)\b", "", rhs_p)):
                tok = tok.strip()
                if tok and tok not in ("vdd", "gnd") and tok not in outputs:
                    outputs.append(tok)
        else:
            cur_dir = None
            for tok in port_hdr.split(","):
                tok = tok.strip()
                if not tok:
                    continue
                if re.match(r"^(?:in|input)\b", tok):
                    cur_dir = "input"
                    tok = re.sub(r"^(?:in|input)\b", "", tok).strip()
                elif re.match(r"^(?:out|output)\b", tok):
                    cur_dir = "output"
                    tok = re.sub(r"^(?:out|output)\b", "", tok).strip()
                elif re.match(r"^inout\b", tok):
                    cur_dir = "inout"
                    tok = re.sub(r"^inout\b", "", tok).strip()
                if tok and tok not in ("vdd", "gnd"):
                    if cur_dir == "input" and tok not in inputs:
                        inputs.append(tok)
                    elif cur_dir == "output" and tok not in outputs:
                        outputs.append(tok)

        stmts = [s.strip() for s in body.split(";") if s.strip()]
        instances = []
        tmp_idx = [0]

        def new_tmp():
            tmp_idx[0] += 1
            return f"_n{tmp_idx[0]}"

        for st in stmts:
            if re.match(r"^(in|input|out|output|wire)\b", st):
                parts = re.split(r"\s+", st, maxsplit=1)
                kw = parts[0]
                if len(parts) > 1:
                    names = [x.strip() for x in parts[1].split(",") if x.strip()]
                    if kw in ("in", "input"):
                        for n in names:
                            if n not in ("vdd", "gnd") and n not in inputs:
                                inputs.append(n)
                    elif kw in ("out", "output"):
                        for n in names:
                            if n not in outputs:
                                outputs.append(n)
                continue

            # Equation: [assign] y = expr
            ma = re.match(r"^(?:assign\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$", st, flags=re.S)
            if ma:
                lhs = ma.group(1)
                rhs = ma.group(2).strip()
                # Check functional call: out = op(arg1, arg2)
                mf = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*\(([^()]*)\)$", rhs)
                if mf and (mf.group(1) in OP_TO_CELL or mf.group(1) in known_custom):
                    op = mf.group(1)
                    args = [a.strip() for a in mf.group(2).split(",") if a.strip()]
                    if op in OP_TO_CELL:
                        cell = OP_TO_CELL[op]
                        out_pins, in_pins = _primitive_pins(cell, lhs, args)
                    else:
                        c_in, c_out = known_custom[op]
                        if len(c_out) != 1:
                            raise ValueError(f"Module '{op}' has {len(c_out)} outputs; use structural instantiation instead of '='")
                        cell = op
                        out_pins = [(c_out[0], lhs)]
                        in_pins = list(zip(c_in, args))
                    instances.append([cell, f"U{len(instances)+1}", out_pins, in_pins])
                    continue

                rhs_tokens = tokenize_expr(rhs)

                def emit_gate(op, args):
                    cell = OP_TO_CELL[op]
                    out_net = new_tmp()
                    inst_name = f"U{len(instances) + 1}"
                    out_pins, in_pins = _primitive_pins(cell, out_net, args)
                    instances.append([cell, inst_name, out_pins, in_pins])
                    return out_net

                ep = ExprParser(rhs_tokens, emit_gate)
                final_net = ep.parse(0)
                if ep.pos != len(rhs_tokens):
                    raise ValueError(f"Unexpected trailing tokens in equation: {rhs_tokens[ep.pos:]}")
                if instances and instances[-1][2] == [("vout", final_net)]:
                    instances[-1][2] = [("vout", lhs)]
                else:
                    raise ValueError(f"Direct wire assignment '{lhs} = {final_net}' without gate is not supported")
                continue

            # Structural: <op> <inst>(...)
            ms = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)$", st, flags=re.S)
            if ms:
                op, inst_name, args_str = ms.group(1), ms.group(2), ms.group(3).strip()
                if op not in OP_TO_CELL and op not in known_custom:
                    raise ValueError(f"Unknown gate/module: {op!r}. Import its .thdl file with: import \"path/to/{op}.thdl\";")
                if op in OP_TO_CELL:
                    cell = OP_TO_CELL[op]
                    if "." in args_str:
                        port_map = dict(re.findall(r"\.([A-Za-z0-9_]+)\s*\(\s*([A-Za-z0-9_]+)\s*\)", args_str))
                        out_net = port_map["vout"]
                        in_nets = [port_map["vin"]] if cell in ("st_inverter", "pt_inverter", "nt_inverter") else [port_map["vin1"], port_map["vin2"]]
                    else:
                        args = [a.strip() for a in args_str.split(",") if a.strip()]
                        out_net = args[0]
                        in_nets = args[1:]
                    out_pins, in_pins = _primitive_pins(cell, out_net, in_nets)
                else:
                    cell = op
                    c_in, c_out = known_custom[op]
                    if "." in args_str:
                        port_map = dict(re.findall(r"\.([A-Za-z0-9_]+)\s*\(\s*([A-Za-z0-9_]+)\s*\)", args_str))
                        out_pins = [(p, port_map[p]) for p in c_out if p in port_map]
                        in_pins = [(p, port_map[p]) for p in c_in if p in port_map]
                    else:
                        args = [a.strip() for a in args_str.split(",") if a.strip()]
                        if len(args) != len(c_out) + len(c_in):
                            raise ValueError(
                                f"Module '{op}' expects {len(c_out)} outputs ({c_out}) + {len(c_in)} inputs ({c_in}), got {len(args)} args"
                            )
                        out_pins = list(zip(c_out, args[:len(c_out)]))
                        in_pins = list(zip(c_in, args[len(c_out):]))
                instances.append([cell, inst_name, out_pins, in_pins])
                continue

            raise ValueError(f"Unrecognized statement: {st!r}")

        if not inputs or not outputs:
            raise ValueError(f"Module '{mod_name}' must declare at least one input and one output")

        seen_insts = set()
        for _, iname, _, _ in instances:
            if iname in seen_insts:
                raise ValueError(f"Duplicate instance name '{iname}' in module '{mod_name}'")
            seen_insts.add(iname)

        known_custom[mod_name] = (inputs, outputs)
        modules.append((mod_name, inputs, outputs, instances))

    return modules


def topo_levels(inputs, instances):
    net_level = {inp: 0 for inp in inputs}
    for c in ("0", "1", "2"):
        net_level[c] = 0
    inst_level = {}
    remaining = list(range(len(instances)))
    while remaining:
        progressed = False
        for idx in list(remaining):
            _, _, out_pins, in_pins = instances[idx]
            in_nets = [n for _, n in in_pins]
            out_nets = [n for _, n in out_pins]
            if all(n in net_level for n in in_nets):
                lvl = 1 + max((net_level[n] for n in in_nets), default=0)
                inst_level[idx] = lvl
                for n in out_nets:
                    net_level[n] = lvl
                remaining.remove(idx)
                progressed = True
        if not progressed:
            # Fallback if cycle or undeclared wire
            for idx in remaining:
                inst_level[idx] = 1
            break
    return inst_level


def generate_skill_and_run(mod_name, inputs, outputs, instances, lib_name, gate_lib=DEFAULT_LIB, lib_path=None, do_sim=False, do_export=False, display="v", print_mode="n", connect="l", period_ns=1000):
    lib_dir = ensure_lib(lib_name, lib_path)
    inst_lvl = topo_levels(inputs, instances)
    max_lvl = max(inst_lvl.values()) if inst_lvl else 1
    uses_const1 = any(n == "1" for _, _, _, in_pins in instances for _, n in in_pins)
    x_offset = 2.0 if uses_const1 else 0.0

    # Group instances by level for clean grid placement
    by_lvl = {}
    for idx, lvl in inst_lvl.items():
        by_lvl.setdefault(lvl, []).append(idx)

    max_rows = max((len(v) for v in by_lvl.values()), default=1)
    y_chan_base = round((max_rows - 1) * 1.25 + 1.5, 4)
    if connect == "w":
        y_vdd = round(max(2.5, y_chan_base + (len(instances) + len(inputs) + 3) * 0.1875 + 0.75), 4)
        col_w = round(4.0 + max_rows * 0.4375, 4)
    else:
        y_vdd = round(max(2.5, max_rows * 1.25 + 1.5), 4)
        col_w = round(2.75 + max_rows * 0.25, 4)
    y_gnd = round(-y_vdd, 4)
    x_out = round(1.5 + x_offset + max_lvl * col_w, 4)

    il_lines = [
        f'libName = "{lib_name}"',
        f'gateLib = "{gate_lib}"',
        f'libPath = "{lib_dir}"',
        'unless(ddGetObj(libName) ddCreateLib(libName libPath))',
        'ipinMaster = dbOpenCellViewByType("basic" "ipin" "symbol" nil "r")',
        'opinMaster = dbOpenCellViewByType("basic" "opin" "symbol" nil "r")',
        'vdcMaster  = dbOpenCellViewByType("analogLib" "vdc" "symbol" nil "r")',
        'vpwlMaster = dbOpenCellViewByType("analogLib" "vpwl" "symbol" nil "r")',
        'gndMaster  = dbOpenCellViewByType("analogLib" "gnd" "symbol" nil "r")',
        'vddMaster  = dbOpenCellViewByType("analogLib" "vdd" "symbol" nil "r")',
        """
procedure(getPinWorldCenter(inst pinName)
  let((term fig bbox x0 y0 x1 y1)
    term = car(setof(x inst~>master~>terminals x~>name == pinName))
    unless(term error("Pin %s not found on %s" pinName inst~>cellName))
    fig = car(term~>pins)~>fig
    bbox = dbTransformBBox(fig~>bBox inst~>transform)
    x0 = caar(bbox) y0 = cadar(bbox)
    x1 = caadr(bbox) y1 = cadadr(bbox)
    list((x0 + x1) / 2.0 (y0 + y1) / 2.0)
  )
)
procedure(wireSeg(cv p1 p2)
  let((x1 y1 x2 y2)
    x1 = car(p1) y1 = cadr(p1)
    x2 = car(p2) y2 = cadr(p2)
    unless(abs(x1 - x2) < 1e-4 && abs(y1 - y2) < 1e-4
      schCreateWire(cv "route" "full" list(list(x1 y1) list(x2 y2)) 0.0625 0.0625 0.0)
    )
  )
)
procedure(wireL(cv p1 p2 @optional (horizFirst t))
  let((x1 y1 x2 y2 mid)
    x1 = car(p1) y1 = cadr(p1)
    x2 = car(p2) y2 = cadr(p2)
    if(abs(x1 - x2) < 1e-4 || abs(y1 - y2) < 1e-4 then
      wireSeg(cv list(x1 y1) list(x2 y2))
    else
      mid = if(horizFirst list(x2 y1) list(x1 y2))
      wireSeg(cv list(x1 y1) mid)
      wireSeg(cv mid list(x2 y2))
    )
  )
)
procedure(stubLabel(cv inst pinName dx dy netName)
  let((pt pt2 w)
    pt = getPinWorldCenter(inst pinName)
    pt2 = list(car(pt) + dx cadr(pt) + dy)
    w = car(schCreateWire(cv "route" "full" list(pt pt2) 0.0625 0.0625 0.0))
    schCreateWireLabel(cv w pt2 netName "centerCenter" "R0" "stick" 0.0625 nil)
  )
)
procedure(cleanOpenWrite(lib cell view viewType)
  let((obj)
    obj = ddGetObj(lib cell view)
    when(obj ddDeleteObj(obj))
    dbOpenCellViewByType(lib cell view viewType "w")
  )
)
""",
        f'cv = cleanOpenWrite(libName "{mod_name}" "schematic" "schematic")',
        f'schCreatePin(cv ipinMaster "vdd" "input" nil list(-1.25 {y_vdd}) "R0")',
        f'schCreatePin(cv ipinMaster "gnd" "input" nil list(-1.25 {y_gnd}) "R0")',
    ]
    if connect == "l":
        il_lines.extend([
            f'w_vdd = car(schCreateWire(cv "route" "full" list(list(-1.25 {y_vdd}) list(-1.0 {y_vdd})) 0.0625 0.0625 0.0))',
            f'schCreateWireLabel(cv w_vdd list(-1.0 {y_vdd}) "vdd" "centerCenter" "R0" "stick" 0.0625 nil)',
            f'w_gnd = car(schCreateWire(cv "route" "full" list(list(-1.25 {y_gnd}) list(-1.0 {y_gnd})) 0.0625 0.0625 0.0))',
            f'schCreateWireLabel(cv w_gnd list(-1.0 {y_gnd}) "gnd" "centerCenter" "R0" "stick" 0.0625 nil)',
        ])
    else:
        il_lines.extend([
            f'wireSeg(cv list(-1.25 {y_vdd}) list({x_out - 0.5} {y_vdd}))',
            f'wireSeg(cv list(-1.25 {y_gnd}) list({x_out - 0.5} {y_gnd}))',
        ])

    in_pin_pts = {}
    for i, inp in enumerate(inputs):
        y = round((len(inputs) - 1) * 0.5 - i * 1.0, 4)
        in_pin_pts[inp] = (-1.25, y)
        il_lines.append(f'schCreatePin(cv ipinMaster "{inp}" "input" nil list(-1.25 {y}) "R0")')
        if connect == "l":
            il_lines.append(f'w_in = car(schCreateWire(cv "route" "full" list(list(-1.25 {y}) list(-1.0 {y})) 0.0625 0.0625 0.0))')
            il_lines.append(f'schCreateWireLabel(cv w_in list(-1.0 {y}) "{inp}" "centerCenter" "R0" "stick" 0.0625 nil)')

    out_pin_pts = {}
    for i, outp in enumerate(outputs):
        y = round((len(outputs) - 1) * 0.5 - i * 1.0, 4)
        out_pin_pts[outp] = (x_out, y)
        il_lines.append(f'schCreatePin(cv opinMaster "{outp}" "output" nil list({x_out} {y}) "R0")')
        if connect == "l":
            il_lines.append(f'w_out = car(schCreateWire(cv "route" "full" list(list({x_out} {y}) list({x_out - 0.25} {y})) 0.0625 0.0625 0.0))')
            il_lines.append(f'schCreateWireLabel(cv w_out list({x_out - 0.25} {y}) "{outp}" "centerCenter" "R0" "stick" 0.0625 nil)')

    # Optional constant '1' generator: vdd - R(1M) - out1 - R(1M) - gnd, vout = sti(out1)
    if uses_const1:
        il_lines.extend([
            'resMaster = dbOpenCellViewByType("analogLib" "res" "symbol" nil "r")',
            'R_C1_TOP = schCreateInst(cv resMaster "R_C1_TOP" list(0.25 1.0) "R0")',
            'dbReplaceProp(R_C1_TOP "r" "string" "1M")',
            'R_C1_BOT = schCreateInst(cv resMaster "R_C1_BOT" list(0.25 -1.0) "R0")',
            'dbReplaceProp(R_C1_BOT "r" "string" "1M")',
            'dbClose(resMaster)',
            'm_sti = dbOpenCellViewByType(gateLib "st_inverter" "symbol" nil "r")',
            'U_CONST1 = schCreateInst(cv m_sti "U_CONST1" list(0.75 0.0) "R0")',
            'dbClose(m_sti)',
        ])
        if connect == "l":
            il_lines.extend([
                'stubLabel(cv R_C1_TOP "PLUS" 0.0 0.25 "vdd")',
                'stubLabel(cv R_C1_TOP "MINUS" 0.0 -0.25 "_c1_mid")',
                'stubLabel(cv R_C1_BOT "PLUS" 0.0 0.25 "_c1_mid")',
                'stubLabel(cv R_C1_BOT "MINUS" 0.0 -0.25 "gnd")',
                'stubLabel(cv U_CONST1 "vdd" 0.0 0.125 "vdd")',
                'stubLabel(cv U_CONST1 "gnd" 0.0 -0.125 "gnd")',
                'stubLabel(cv U_CONST1 "vin" -0.25 0.0 "_c1_mid")',
                'stubLabel(cv U_CONST1 "vout" 0.25 0.0 "_const1")',
            ])
        else:
            il_lines.extend([
                f'wireL(cv getPinWorldCenter(R_C1_TOP "PLUS") list(car(getPinWorldCenter(R_C1_TOP "PLUS")) {y_vdd}) nil)',
                'wireL(cv getPinWorldCenter(R_C1_TOP "MINUS") getPinWorldCenter(R_C1_BOT "PLUS") t)',
                f'wireL(cv getPinWorldCenter(R_C1_BOT "MINUS") list(car(getPinWorldCenter(R_C1_BOT "MINUS")) {y_gnd}) nil)',
                f'vp = getPinWorldCenter(U_CONST1 "vdd") wireSeg(cv vp list(car(vp) {y_vdd}))',
                f'gp = getPinWorldCenter(U_CONST1 "gnd") wireSeg(cv gp list(car(gp) {y_gnd}))',
                'wireL(cv getPinWorldCenter(R_C1_BOT "PLUS") getPinWorldCenter(U_CONST1 "vin") t)',
            ])

    # Place all gate instances cleanly aligned per column
    const_lbl = {"0": "gnd", "1": "_const1", "2": "vdd"}
    for lvl, idxs in sorted(by_lvl.items()):
        x_base = 0.75 + x_offset + (lvl - 1) * col_w
        x_vdd_bus = round(x_base - 0.25, 4)
        x_gnd_bus = round(x_base + 1.25, 4)
        for row_i, idx in enumerate(idxs):
            x = round(x_base, 4)
            cell, inst_name, out_pins, in_pins = instances[idx]
            y = round((len(idxs) - 1) * 1.25 - row_i * 2.5, 4)
            il_lines.append(
                f'm = dbOpenCellViewByType(gateLib "{cell}" "symbol" nil "r") '
                f'unless(m m = dbOpenCellViewByType(libName "{cell}" "symbol" nil "r"))'
            )
            il_lines.append(f'{inst_name} = schCreateInst(cv m "{inst_name}" list({x} {y}) "R0")')
            if connect == "l":
                il_lines.append(f'stubLabel(cv {inst_name} "vdd" 0.0 0.125 "vdd")')
                il_lines.append(f'stubLabel(cv {inst_name} "gnd" 0.0 -0.125 "gnd")')
                for pin_name, out_net in out_pins:
                    il_lines.append(f'stubLabel(cv {inst_name} "{pin_name}" 0.25 0.0 "{out_net}")')
                for pin_name, in_net in in_pins:
                    lbl = const_lbl.get(in_net, in_net)
                    il_lines.append(f'stubLabel(cv {inst_name} "{pin_name}" -0.25 0.0 "{lbl}")')
            else:
                il_lines.append(
                    f'vp = getPinWorldCenter({inst_name} "vdd") '
                    f'v_mid = list(car(vp) cadr(vp) + 0.125) '
                    f'wireSeg(cv vp v_mid) '
                    f'wireL(cv v_mid list({x_vdd_bus} {y_vdd}) t)'
                )
                il_lines.append(
                    f'gp = getPinWorldCenter({inst_name} "gnd") '
                    f'g_mid = list(car(gp) cadr(gp) - 0.125) '
                    f'wireSeg(cv gp g_mid) '
                    f'wireL(cv g_mid list({x_gnd_bus} {y_gnd}) t)'
                )
            il_lines.append('dbClose(m)')

    if connect == "w":
        # Build net connectivity map with (level, SKILL expr) and route via gutters + top channel
        net_driver = {}   # net -> (drv_lvl, SKILL expr for point)
        net_loads = {}    # net -> list of (dst_lvl, SKILL expr for point)
        for inp, pt in in_pin_pts.items():
            net_driver[inp] = (0, f'list({pt[0]} {pt[1]})')
        net_driver["0"] = (0, f'list(-1.25 {y_gnd})')
        net_driver["2"] = (0, f'list(-1.25 {y_vdd})')
        if uses_const1:
            net_driver["1"] = (0, 'getPinWorldCenter(U_CONST1 "vout")')
        for idx, (cell, inst_name, out_pins, in_pins) in enumerate(instances):
            lvl = inst_lvl[idx]
            for pin_name, out_net in out_pins:
                net_driver[out_net] = (lvl, f'getPinWorldCenter({inst_name} "{pin_name}")')
            for pin_name, in_net in in_pins:
                net_loads.setdefault(in_net, []).append((lvl, f'getPinWorldCenter({inst_name} "{pin_name}")'))
        for outp, pt in out_pin_pts.items():
            net_loads.setdefault(outp, []).append((max_lvl + 1, f'list({pt[0]} {pt[1]})'))

        in_trk_idx = 0
        lvl_out_trk = {}
        lvl_in_trk = {}
        chan_idx = 0

        for net, (drv_lvl, src_expr) in net_driver.items():
            dst_list = net_loads.get(net, [])
            if not dst_list:
                continue

            if net == "1":
                x_trk = round(0.75 + 1.5, 4)
            elif drv_lvl == 0:
                x_trk = round(-0.75 + in_trk_idx * 0.1875, 4)
                in_trk_idx += 1
            else:
                t_i = lvl_out_trk.get(drv_lvl, 0)
                lvl_out_trk[drv_lvl] = t_i + 1
                x_trk = round(0.75 + x_offset + (drv_lvl - 1) * col_w + 1.5 + t_i * 0.1875, 4)

            adj_dsts = [de for dl, de in dst_list if dl == drv_lvl + 1]
            skip_by_lvl = {}
            for dl, de in dst_list:
                if dl != drv_lvl + 1:
                    skip_by_lvl.setdefault(dl, []).append(de)

            il_lines.append(f'sp = {src_expr}')
            il_lines.append(f'wireSeg(cv sp list({x_trk} cadr(sp)))')
            il_lines.append('ys = list(cadr(sp))')

            for de in adj_dsts:
                il_lines.append(f'dp = {de}')
                il_lines.append(f'wireSeg(cv list({x_trk} cadr(dp)) dp)')
                il_lines.append('ys = cons(cadr(dp) ys)')

            if skip_by_lvl:
                y_chan = round(y_chan_base + chan_idx * 0.1875, 4)
                chan_idx += 1
                il_lines.append(f'ys = cons({y_chan} ys)')
                for dl, des in sorted(skip_by_lvl.items()):
                    if dl > max_lvl:
                        x_in_trk = round(x_out - 0.5 - lvl_in_trk.get(dl, 0) * 0.1875, 4)
                    else:
                        x_base_dl = 0.75 + x_offset + (dl - 1) * col_w
                        x_in_trk = round(x_base_dl - 0.5 - lvl_in_trk.get(dl, 0) * 0.1875, 4)
                    lvl_in_trk[dl] = lvl_in_trk.get(dl, 0) + 1
                    il_lines.append(f'wireSeg(cv list({x_trk} {y_chan}) list({x_in_trk} {y_chan}))')
                    il_lines.append(f'ys_in = list({y_chan})')
                    for de in des:
                        il_lines.append(f'dp = {de}')
                        il_lines.append(f'wireSeg(cv list({x_in_trk} cadr(dp)) dp)')
                        il_lines.append('ys_in = cons(cadr(dp) ys_in)')
                    il_lines.append('ys_in = sort(ys_in \x27lessp)')
                    il_lines.append(f'for(k 0 length(ys_in)-2 wireSeg(cv list({x_in_trk} nth(k ys_in)) list({x_in_trk} nth(k+1 ys_in))))')

            il_lines.append('ys = sort(ys \x27lessp)')
            il_lines.append(f'for(k 0 length(ys)-2 wireSeg(cv list({x_trk} nth(k ys)) list({x_trk} nth(k+1 ys))))')

    il_lines.extend([
        f'printf("schCheck {mod_name}: %L\\n" schCheck(cv))',
        'dbSave(cv)',
        'dbClose(cv)',
        f'sym = cleanOpenWrite(libName "{mod_name}" "symbol" "schematicSymbol")',
    ])

    # Build clean dynamic symbol for any number of inputs/outputs
    sym_h = max(0.375, 0.25 * max(len(inputs), len(outputs)) + 0.125)
    il_lines.extend([
        f'dbCreateRect(sym list("device" "drawing") list(list(0.0 {-sym_h}) list(1.0 {sym_h})))',
        f'dbCreateLabel(sym list("annotate" "drawing7") list(0.5 0.0) "{mod_name}" "centerCenter" "R0" "stick" 0.0625)',
        f'dbCreateLabel(sym list("annotate" "drawing7") list(0.5 {sym_h + 0.125}) "[@instanceName]" "centerCenter" "R0" "stick" 0.0625)',
        'procedure(addSymPin(cv name dir x y)',
        '  let((fig net term)',
        '    fig = dbCreateRect(cv list("pin" "drawing") list(list(x-0.025 y-0.025) list(x+0.025 y+0.025)))',
        '    net = dbMakeNet(cv name)',
        '    term = dbCreateTerm(net name dir)',
        '    dbCreatePin(net fig name)',
        '    dbCreateLabel(cv list("pin" "label") list(x y) name "centerCenter" "R0" "stick" 0.05)',
        '  )',
        ')',
        f'addSymPin(sym "vdd" "input" 0.5 {sym_h})',
        f'addSymPin(sym "gnd" "input" 0.5 {-sym_h})',
    ])
    for i, inp in enumerate(inputs):
        py = round((len(inputs) - 1) * 0.125 - i * 0.25, 4)
        il_lines.append(f'addSymPin(sym "{inp}" "input" 0.0 {py})')
    for i, outp in enumerate(outputs):
        py = round((len(outputs) - 1) * 0.125 - i * 0.25, 4)
        il_lines.append(f'addSymPin(sym "{outp}" "output" 1.0 {py})')
    il_lines.extend([
        'dbSave(sym)',
        'dbClose(sym)',
    ])

    # Create <mod_name>_tb schematic with 3^K PWL stimulus
    tb_name = f"{mod_name}_tb"
    n_in = len(inputs)
    n_states = 3 ** n_in
    stop_ns = n_states * period_ns
    il_lines.extend([
        f'tb = cleanOpenWrite(libName "{tb_name}" "schematic" "schematic")',
        'schCreateInst(tb vddMaster "I_VDD" list(-2.0 0.0) "R0")',
        'schCreateInst(tb gndMaster "I_GND" list(0.0 -1.5) "R0")',
        'v0 = schCreateInst(tb vdcMaster "V0" list(-2.0 -0.75) "R0")',
        'dbReplaceProp(v0 "vdc" "string" "1.8")',
        'stubLabel(tb v0 "PLUS" 0.0 0.125 "vdd!")',
        'stubLabel(tb v0 "MINUS" 0.0 -0.125 "gnd!")',
        f'dutM = dbOpenCellViewByType(libName "{mod_name}" "symbol" nil "r")',
        'dut = schCreateInst(tb dutM "I0" list(1.0 0.0) "R0")',
        'stubLabel(tb dut "vdd" 0.0 0.125 "vdd!")',
        'stubLabel(tb dut "gnd" 0.0 -0.125 "gnd!")',
    ])
    for i, outp in enumerate(outputs):
        oy = round((len(outputs) - 1) * 0.25 - i * 0.5, 4)
        il_lines.append(f'schCreatePin(tb opinMaster "{outp}" "output" nil list(3.0 {oy}) "R0")')
        il_lines.append(f'stubLabel(tb dut "{outp}" 0.25 0.0 "{outp}")')

    levels_v = ["0", "0.9", "1.8"]
    for i, inp in enumerate(inputs):
        # Generate PWL pairs for input i across all 3^K states
        pairs = []
        period_states = 3 ** (n_in - 1 - i)
        prev_v = None
        for st_idx in range(n_states):
            val = levels_v[(st_idx // period_states) % 3]
            t0 = st_idx * period_ns
            t1 = (st_idx + 1) * period_ns
            if prev_v is None:
                pairs.append(("0", val))
            elif val != prev_v:
                pairs.append((f"{t0}n", prev_v))
                pairs.append((f"{t0 + 1}n", val))
            prev_v = val
        pairs.append((f"{stop_ns}n", prev_v))

        vx = -1.0 - i * 0.75
        il_lines.append(f'schCreatePin(tb ipinMaster "{inp}" "input" nil list({vx} 1.0) "R0")')
        il_lines.append(f'stubLabel(tb dut "{inp}" -0.25 0.0 "{inp}")')
        il_lines.append(f'vi = schCreateInst(tb vpwlMaster "V{i+1}" list({vx} -0.5) "R0")')
        il_lines.append(f'stubLabel(tb vi "PLUS" 0.0 0.125 "{inp}")')
        il_lines.append('stubLabel(tb vi "MINUS" 0.0 -0.125 "gnd!")')
        il_lines.append(f'dbReplaceProp(vi "tvpairs" "int" {len(pairs)})')
        il_lines.append('dbReplaceProp(vi "dc" "string" "0")')
        il_lines.append('dbReplaceProp(vi "vdc" "string" "0")')
        for p_idx, (pt_t, pt_v) in enumerate(pairs, 1):
            il_lines.append(f'dbReplaceProp(vi "t{p_idx}" "string" "{pt_t}")')
            il_lines.append(f'dbReplaceProp(vi "v{p_idx}" "string" "{pt_v}")')

    il_lines.extend([
        f'printf("schCheck {tb_name}: %L\\n" schCheck(tb))',
        'dbSave(tb)',
        'dbClose(tb)',
        'dbClose(dutM)',
        'exit()',
    ])

    with tempfile.NamedTemporaryFile("w", suffix=".il", delete=False) as tf:
        tf.write("\n".join(il_lines) + "\n")
        il_path = tf.name

    try:
        try:
            res = subprocess.run(
                ["ocean", "-nograph"],
                input=open(il_path).read(),
                cwd=CADENCE_WORK,
                capture_output=True,
                text=True,
                timeout=30,
                check=True,
            )
        except subprocess.TimeoutExpired as e:
            print("OCEAN TIMEOUT STDOUT:", (e.stdout or b"").decode(errors="ignore")[-1500:])
            raise
        for line in res.stdout.splitlines():
            if "schCheck" in line or "Error" in line:
                print(line)
    finally:
        os.remove(il_path)

    # Clone config/tran_test1/maestro from st_nand2_tb (in target lib or fallback resistor_based)
    lib_dir = get_lib_dir(lib_name)
    tb_dir = os.path.join(lib_dir, tb_name)
    ref_dir = os.path.join(lib_dir, "st_nand2_tb")
    if not os.path.isdir(ref_dir):
        ref_dir = os.path.join(get_lib_dir(DEFAULT_LIB), "st_nand2_tb")
    circuit_sim_dir = os.path.join(os.path.dirname(os.path.dirname(lib_dir)), "circuit_simulation")
    for sub in ("config", "tran_test1", "maestro"):
        dst = os.path.join(tb_dir, sub)
        subprocess.run(["rm", "-rf", dst], check=True)
        subprocess.run(["cp", "-a", os.path.join(ref_dir, sub), dst], check=True)
    subprocess.run(["find", tb_dir, "-name", "*.cdslck*", "-delete"], check=True)
    for fname in ("config/expand.cfg", "tran_test1/ADE_state.info", "maestro/maestro.sdb"):
        fpath = os.path.join(tb_dir, fname)
        txt = open(fpath).read().replace("st_nand2_tb", tb_name).replace(DEFAULT_LIB, lib_name)
        open(fpath, "w").write(txt)
    # Update stop time in tran_test1/analyses.state
    ana_p = os.path.join(tb_dir, "tran_test1/analyses.state")
    open(ana_p, "w").write(open(ana_p).read().replace('"900n"', f'"{stop_ns}n"'))

    print(f"Generated {lib_name}/{mod_name} (schematic, symbol) and {tb_name} (schematic, config, tran_test1, maestro).")

    if do_sim:
        ocn_lines = [
            "simulator('spectre)",
            f'design("{lib_name}" "{tb_name}" "config")',
            f'modelFile(\'("{MODEL_SCS}" "stat"))',
            f'analysis(\'tran ?stop "{stop_ns}n" ?method "trap")',
            "save('v " + " ".join(f'"/{x}"' for x in inputs + outputs) + ")",
            "temp(27)",
            'desVar("r" "1M")',
            "createNetlist(?recreateAll t)",
            "run()",
            'selectResult("tran")',
        ]
        sample_offset = max(1, int(period_ns * 0.9))
        sample_times = " ".join(f"{st_idx * period_ns + sample_offset}n" for st_idx in range(n_states))
        if display == "l":
            ocn_lines.append('procedure(v2l(v) if(v < 0.45 "0" if(v < 1.35 "1" "2")))')
            in_vals = " ".join(f'v2l(value(v("/{x}") tm))' for x in inputs)
            out_vals = " ".join(f'v2l(value(v("/{x}") tm))' for x in outputs)
        else:
            in_vals = " ".join(f'value(v("/{x}") tm)' for x in inputs)
            out_vals = " ".join(f'value(v("/{x}") tm)' for x in outputs)

        ocn_lines.append(f'printf("=== {tb_name} Verification ===\\n")')
        if print_mode == "t":
            header = " ".join(inputs + outputs)
            ocn_lines.append(f'printf("{header}\\n")')
            if display == "l":
                row_fmt = " ".join("%s" for _ in (inputs + outputs))
            else:
                in_fmts = " ".join("%.1f" for _ in inputs)
                out_fmts = " ".join("%.4f" for _ in outputs)
                row_fmt = f"{in_fmts} {out_fmts}".strip()
            ocn_lines.append(
                f'progn(foreach(tm list({sample_times}) printf("{row_fmt}\\n" {in_vals} {out_vals})) t)'
            )
        else:
            if display == "l":
                in_fmts = " ".join(f"{x}=%s" for x in inputs)
                out_fmts = " ".join(f"{x}=%s" for x in outputs)
            else:
                in_fmts = " ".join(f"{x}=%.1f" for x in inputs)
                out_fmts = " ".join(f"{x}=%.4f" for x in outputs)
            ocn_lines.append(
                f'progn(foreach(tm list({sample_times}) printf("  {in_fmts} -> {out_fmts}\\n" {in_vals} {out_vals})) t)'
            )
        ocn_lines.append("exit()")
        with tempfile.NamedTemporaryFile("w", suffix=".ocn", delete=False) as tf:
            tf.write("\n".join(ocn_lines) + "\n")
            ocn_path = tf.name
        try:
            sres = subprocess.run(["ocean", "-nograph"], input=open(ocn_path).read(), cwd=CADENCE_WORK, capture_output=True, text=True, timeout=60, check=True)
            in_verify = False
            for line in sres.stdout.splitlines():
                if "ADE-3071" in line or "Errors:" in line:
                    print(line)
                elif "===" in line:
                    in_verify = True
                    print(line.lstrip("> ") if line.startswith("> ") else line)
                elif in_verify:
                    stripped = line.lstrip("> ").strip()
                    if stripped in ("", "t", "nil"):
                        continue
                    if stripped.startswith("exit"):
                        in_verify = False
                        continue
                    print(line.lstrip("> ") if line.startswith("> ") else line)
        finally:
            os.remove(ocn_path)

    if do_export:
        print(f"Exporting {mod_name} schematic and ViVA waveform to {circuit_sim_dir}/...")
        os.makedirs(os.path.join(circuit_sim_dir, "cadence_schematics"), exist_ok=True)
        os.makedirs(os.path.join(circuit_sim_dir, "cadence_waveforms"), exist_ok=True)
        sch_out = os.path.join(circuit_sim_dir, "cadence_schematics", f"{mod_name}.png")
        wav_out = os.path.join(circuit_sim_dir, "cadence_waveforms", f"{mod_name}.png")
        all_sigs = inputs + outputs
        strips = " ".join(str(i + 1) for i in range(len(all_sigs)))
        v_list = " ".join(f'v("/{s}")' for s in all_sigs)
        e_list = " ".join(f'"{s}"' for s in all_sigs)
        exp_il = f"""
winSch = geOpen(?lib "{lib_name}" ?cell "{mod_name}" ?view "schematic" ?mode "r")
when(winSch
  hiResizeWindow(winSch list(0:0 1600:1200))
  hiZoomAbsoluteScale(winSch 0.9)
  hiExportImage(?fileName "{sch_out}" ?window winSch ?bgType 'white ?exportRegion 'entire)
  hiCloseWindow(winSch)
)
openResults("/home/dhruv/simulation/{tb_name}/spectre/config/psf")
selectResult("tran")
win = awvCreatePlotWindow()
awvPlotWaveform(win list({v_list}) ?expr list({e_list}) ?stripNumber list({strips}))
saveGraphImage(?window win ?fileName "{wav_out}" ?backgroundColor "white" ?width 1200 ?height 900 ?units "pixels" ?enableTitle t ?enableLegend t ?enableAxes t ?enableGrids t ?saveAllSubwindows t ?saveEachSubwindowSeparately nil)
awvCloseWindow(win)
exit()
"""
        with tempfile.NamedTemporaryFile("w", suffix=".il", delete=False) as tf:
            tf.write(exp_il)
            exp_path = tf.name
        xvfb = subprocess.Popen(["/home/dhruv/.local/bin/Xvfb", ":94", "-screen", "0", "1600x1200x24"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            env = os.environ.copy()
            env["DISPLAY"] = ":94"
            subprocess.run(["timeout", "60", "virtuoso", "-log", "/tmp/v_tgen.log", "-restore", exp_path], cwd=CADENCE_WORK, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["convert", sch_out, "-fill", "#ffffff", "-opaque", "#000000", "-fill", "#0066aa", "-opaque", "#00ffff", "-fill", "#b8860b", "-opaque", "#ffff00", "-fill", "#007700", "-opaque", "#00ff00", sch_out], check=False)
            print(f"Exported {sch_out} and {wav_out}")
        finally:
            xvfb.terminate()
            os.remove(exp_path)


def main():
    ap = argparse.ArgumentParser(description="THDL Compiler (thdlc): Compile .thdl / .v to Cadence Schematic, Symbol, TB, and Spectre Sim")
    ap.add_argument("source_file", help="Path to .thdl or .v source file")
    ap.add_argument("--lib", default=None, help="Target Cadence library name (auto-detected from cwd if omitted)")
    ap.add_argument("--lib-path", default=None, help="Custom directory path for target Cadence library (auto-registered in cds.lib)")
    ap.add_argument("--gate-lib", default=DEFAULT_LIB, help="Source library for primitive gates (default: resistor_based_gates_180nm_v1)")
    ap.add_argument("--sim", action="store_true", help="Run OCEAN/Spectre verification from config view on the top module")
    ap.add_argument("--display", choices=["v", "l"], default="v", help="Display mode for --sim: 'v' for voltages (default), 'l' for logic levels (0, 1, 2)")
    ap.add_argument("--print", dest="print_mode", choices=["t", "n"], default="n", help="Print format for --sim: 'n' for normal (default), 't' for table")
    ap.add_argument("--connect", choices=["w", "l"], default="l", help="Connection style: 'l' for wire labels (default, safe for all circuits), 'w' for full wires")
    ap.add_argument("--period", type=int, default=1000, help="State duration in ns for testbench PWL (default: 1000)")
    ap.add_argument("--export", action="store_true", help="Export white-background Cadence schematic and ViVA waveform PNGs")
    args = ap.parse_args()

    lib_name = args.lib or (os.path.basename(os.path.abspath(args.lib_path)) if args.lib_path else detect_default_lib())
    src_abs = os.path.abspath(args.source_file)
    src = open(src_abs).read()
    modules = parse_thdl(src, base_dir=os.path.dirname(src_abs))
    for idx, (mod_name, inputs, outputs, instances) in enumerate(modules):
        is_top = (idx == len(modules) - 1)
        print(f"Parsed module '{mod_name}' (target_lib={lib_name}, gate_lib={args.gate_lib}): inputs={inputs}, outputs={outputs}, gates={len(instances)}")
        for c, n, out_pins, in_pins in instances:
            in_str = [net for _, net in in_pins]
            out_str = ", ".join(net for _, net in out_pins)
            print(f"  {c} {n}: {in_str} -> {out_str}")
        generate_skill_and_run(
            mod_name, inputs, outputs, instances, lib_name,
            gate_lib=args.gate_lib,
            lib_path=args.lib_path,
            do_sim=(args.sim and is_top),
            do_export=(args.export and is_top),
            display=args.display,
            print_mode=args.print_mode,
            connect=args.connect,
            period_ns=args.period,
        )


if __name__ == "__main__":
    main()
