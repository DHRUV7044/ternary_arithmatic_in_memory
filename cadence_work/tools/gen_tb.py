#!/usr/bin/env python3
"""
Standalone Testbench Generator (`thdl_tb`) for any existing Cadence cell.
Reads input/output pins directly from the cell's symbol (or schematic),
builds <cell>_tb (schematic, config, tran_test1, maestro) with 3^K PWL stimulus,
supports --period and --first-period (initial minimum period), and optionally runs Spectre.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from ternary_gen import (
    CADENCE_WORK,
    DEFAULT_LIB,
    MODEL_SCS,
    detect_default_lib,
    get_lib_dir,
)


def inspect_cell_pins(lib_name, cell_name):
    """Query Cadence symbol (or schematic) terminals via ocean -nograph."""
    ocn = f"""
symCv = dbOpenCellViewByType("{lib_name}" "{cell_name}" "symbol" nil "r")
if(symCv then
  printf("HAS_SYMBOL:1\\n")
  cv = symCv
else
  printf("HAS_SYMBOL:0\\n")
  cv = dbOpenCellViewByType("{lib_name}" "{cell_name}" "schematic" nil "r")
)
unless(cv error("Cell %s/%s (symbol or schematic) not found" "{lib_name}" "{cell_name}"))
foreach(term cv~>terminals
  printf("TERM:%s:%s\\n" term~>name term~>direction)
)
dbClose(cv)
exit()
"""
    res = subprocess.run(
        ["ocean", "-nograph"],
        input=ocn,
        cwd=CADENCE_WORK,
        capture_output=True,
        text=True,
        timeout=30,
    )
    inputs, outputs, power_pins = [], [], []
    has_symbol = False
    for line in res.stdout.splitlines():
        line = line.lstrip("> ").strip()
        if line == "HAS_SYMBOL:1":
            has_symbol = True
        elif line.startswith("TERM:"):
            _, name, direction = line.strip().split(":", 2)
            low = name.lower().rstrip("!")
            if low in ("vdd", "gnd", "vss"):
                power_pins.append(name)
            elif direction == "input":
                inputs.append(name)
            else:
                outputs.append(name)
    if not inputs or not outputs:
        raise RuntimeError(
            f"Could not read inputs/outputs from {lib_name}/{cell_name}.\nOutput:\n{res.stdout}\n{res.stderr}"
        )
    return inputs, outputs, power_pins, has_symbol


def build_tb_and_run(
    lib_name,
    cell_name,
    inputs,
    outputs,
    power_pins,
    has_symbol=True,
    period_ns=1000,
    first_period_ns=None,
    pin_dir="div",
    do_sim=False,
    display="v",
    print_mode="n",
):
    if first_period_ns is None:
        first_period_ns = period_ns

    lib_dir = get_lib_dir(lib_name)
    if not lib_dir:
        raise RuntimeError(f"Library '{lib_name}' not found in cds.lib")

    tb_name = f"{cell_name}_tb"
    n_in = len(inputs)
    n_states = 3 ** n_in
    stop_ns = first_period_ns + max(0, n_states - 1) * period_ns

    def state_start(st_idx):
        if st_idx == 0:
            return 0
        return first_period_ns + (st_idx - 1) * period_ns

    il_lines = [
        f'libName = "{lib_name}"',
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
procedure(addSymPin(sym pinName dir x y)
  let((fig net term)
    fig = dbCreateRect(sym list("pin" "drawing") list(list(x - 0.025 y - 0.025) list(x + 0.025 y + 0.025)))
    net = dbMakeNet(sym pinName)
    term = dbCreateTerm(net pinName dir)
    dbCreatePin(net fig)
    dbCreateLabel(sym list("pin" "annotate") list(x + if(dir=="input" 0.06 -0.06) y) pinName if(dir=="input" "centerLeft" "centerRight") "R0" "stick" 0.05)
  )
)
""",
    ]

    if not has_symbol:
        sym_h = max(0.375, 0.25 * max(len(inputs), len(outputs)) + 0.125)
        il_lines.extend([
            f'sym = cleanOpenWrite(libName "{cell_name}" "symbol" "schematicSymbol")',
            f'dbCreateRect(sym list("device" "drawing") list(list(0.0 {-sym_h}) list(1.0 {sym_h})))',
            f'dbCreateLabel(sym list("annotate" "drawing7") list(0.5 0.0) "{cell_name}" "centerCenter" "R0" "stick" 0.0625)',
        ])
        for pp in power_pins:
            py = sym_h if pp.lower().rstrip("!") == "vdd" else -sym_h
            il_lines.append(f'addSymPin(sym "{pp}" "input" 0.5 {py})')
        for i, inp in enumerate(inputs):
            py = round((len(inputs) - 1) * 0.125 - i * 0.25, 4)
            il_lines.append(f'addSymPin(sym "{inp}" "input" 0.0 {py})')
        for i, outp in enumerate(outputs):
            py = round((len(outputs) - 1) * 0.125 - i * 0.25, 4)
            il_lines.append(f'addSymPin(sym "{outp}" "output" 1.0 {py})')
        il_lines.extend([
            'dbSave(sym)',
            'dbClose(sym)',
            f'printf("Created missing symbol: %s/%s/symbol\\n" libName "{cell_name}")',
        ])

    il_lines.extend([
        f'tb = cleanOpenWrite(libName "{tb_name}" "schematic" "schematic")',
        'schCreateInst(tb vddMaster "I_VDD" list(-2.0 0.0) "R0")',
        'schCreateInst(tb gndMaster "I_GND" list(0.0 -1.5) "R0")',
        'v0 = schCreateInst(tb vdcMaster "V0" list(-2.0 -0.75) "R0")',
        'dbReplaceProp(v0 "vdc" "string" "1.8")',
        'stubLabel(tb v0 "PLUS" 0.0 0.125 "vdd!")',
        'stubLabel(tb v0 "MINUS" 0.0 -0.125 "gnd!")',
        f'dutM = dbOpenCellViewByType(libName "{cell_name}" "symbol" nil "r")',
        'dut = schCreateInst(tb dutM "I0" list(1.0 0.0) "R0")',
    ])

    for pp in power_pins:
        if pp.lower().rstrip("!") == "vdd":
            il_lines.append(f'stubLabel(tb dut "{pp}" 0.0 0.125 "vdd!")')
        else:
            il_lines.append(f'stubLabel(tb dut "{pp}" 0.0 -0.125 "gnd!")')

    for i, outp in enumerate(outputs):
        oy = round((len(outputs) - 1) * 0.25 - i * 0.5, 4)
        il_lines.append(f'schCreatePin(tb opinMaster "{outp}" "output" nil list(3.0 {oy}) "R0")')
        il_lines.append(f'stubLabel(tb dut "{outp}" 0.25 0.0 "{outp}")')

    levels_v = ["0", "0.9", "1.8"]
    for i, inp in enumerate(inputs):
        pairs = []
        prev_v = None
        period_states = (3 ** i) if pin_dir == "mul" else (3 ** (n_in - 1 - i))
        for st_idx in range(n_states):
            val = levels_v[(st_idx // period_states) % 3]
            t0 = state_start(st_idx)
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

    tb_dir = os.path.join(lib_dir, tb_name)
    if os.path.isdir(tb_dir):
        subprocess.run(["find", tb_dir, "-name", "*.cdslck*", "-delete"], check=False)

    with tempfile.NamedTemporaryFile("w", suffix=".il", delete=False) as tf:
        tf.write("\n".join(il_lines) + "\n")
        il_path = tf.name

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
        for line in res.stdout.splitlines():
            if "schCheck" in line or "Error" in line:
                print(line.lstrip("> "))
    finally:
        os.remove(il_path)

    # Clone config/tran_test1/maestro from st_nand2_tb
    tb_dir = os.path.join(lib_dir, tb_name)
    ref_dir = os.path.join(lib_dir, "st_nand2_tb")
    if not os.path.isdir(ref_dir):
        ref_dir = os.path.join(get_lib_dir(DEFAULT_LIB), "st_nand2_tb")
    for sub in ("config", "tran_test1", "maestro"):
        dst = os.path.join(tb_dir, sub)
        subprocess.run(["rm", "-rf", dst], check=True)
        subprocess.run(["cp", "-a", os.path.join(ref_dir, sub), dst], check=True)
    subprocess.run(["find", tb_dir, "-name", "*.cdslck*", "-delete"], check=True)
    for fname in ("config/expand.cfg", "tran_test1/ADE_state.info", "maestro/maestro.sdb"):
        fpath = os.path.join(tb_dir, fname)
        txt = open(fpath).read().replace("st_nand2_tb", tb_name).replace(DEFAULT_LIB, lib_name)
        open(fpath, "w").write(txt)
    ana_p = os.path.join(tb_dir, "tran_test1/analyses.state")
    open(ana_p, "w").write(
        'analysis(tran fields enable (t))\n'
        f'analysis(tran fields stop "{stop_ns}n")\n'
        'analysis(tran fields errpreset "moderate")\n'
        'analysis(tran options method "trap")\n'
    )

    # Store ADE design variable r=1M and all input/output signals in tran_test1 ADE state
    var_p = os.path.join(tb_dir, "tran_test1/variables.state")
    open(var_p, "w").write(
        'savedComponent = (let (tmp1)\n'
        '  tmp1 = (ncons nil)\n'
        '  tmp1->name = "r"\n'
        '  tmp1->expression = "1M"\n'
        '  tmp1->index = 1\n'
        '  list(tmp1)\n'
        ')\n'
    )
    out_p = os.path.join(tb_dir, "tran_test1/outputs.state")
    out_lines = ["_outputList = nil", "_envSaveOptions = nil"]
    for idx_s, sig in enumerate(inputs + outputs, 1):
        col = f"y{((idx_s - 1) % 6) + 2}"
        out_lines.extend([
            "savedComponent = (let (tmp1)",
            "  tmp1 = make_sevOutputStruct()",
            f'  tmp1->signal = "/{sig}"',
            "  tmp1->type = 'net",
            f'  tmp1->selectionDetail = list(list(\'color list("{col}" "drawing")))',
            "  tmp1->plot = 't",
            "  tmp1->save = 't",
            f"  tmp1->index = {idx_s}",
            "  list(tmp1)",
            ")",
            "_outputList = nconc(_outputList savedComponent)",
            "savedComponent = nil",
        ])
    open(out_p, "w").write("\n".join(out_lines) + "\n")

    print(
        f"Generated {lib_name}/{tb_name} (schematic, config, tran_test1, maestro) "
        f"[pin_dir={pin_dir}, first_period={first_period_ns}ns, period={period_ns}ns, stop={stop_ns}ns]."
    )

    if do_sim:
        sample_pts = []
        for st_idx in range(n_states):
            dur = first_period_ns if st_idx == 0 else period_ns
            t_samp = state_start(st_idx) + max(1, int(dur * 0.9))
            sample_pts.append(f"{t_samp}n")
        sample_times = " ".join(sample_pts)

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
            sres = subprocess.run(
                ["ocean", "-nograph"],
                input=open(ocn_path).read(),
                cwd=CADENCE_WORK,
                capture_output=True,
                text=True,
                timeout=90,
                check=True,
            )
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

        # Export ViVA waveform PNG to circuit_simulation/cadence_waveforms/<cell_name>.png
        circuit_sim_dir = os.path.join(os.path.dirname(os.path.dirname(lib_dir)), "circuit_simulation")
        wav_dir = os.path.join(circuit_sim_dir, "cadence_waveforms")
        os.makedirs(wav_dir, exist_ok=True)
        wav_out = os.path.join(wav_dir, f"{cell_name}.png")
        all_sigs = inputs + outputs
        strips = " ".join(str(i + 1) for i in range(len(all_sigs)))
        v_list = " ".join(f'v("/{s}")' for s in all_sigs)
        e_list = " ".join(f'"{s}"' for s in all_sigs)
        exp_il = f"""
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
        xvfb = subprocess.Popen(
            ["/home/dhruv/.local/bin/Xvfb", ":97", "-screen", "0", "1600x1200x24"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            env = os.environ.copy()
            env["DISPLAY"] = ":97"
            subprocess.run(
                ["timeout", "45", "virtuoso", "-nographE", "-log", "/tmp/v_tbt_wav.log", "-restore", exp_path],
                cwd=CADENCE_WORK,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if os.path.exists(wav_out):
                print(f"Saved waveform: {wav_out}")
        finally:
            xvfb.terminate()
            os.remove(exp_path)


def main():
    ap = argparse.ArgumentParser(
        description="Testbench Generator (thdl_tb): Generate 3^K Cadence TB for any existing cell"
    )
    ap.add_argument("cell", help="Existing Cadence cell name (must have symbol or schematic view)")
    ap.add_argument("--lib", default=None, help="Cadence library name (auto-detected if omitted)")
    ap.add_argument("--period", type=int, default=1000, help="Per-state duration in ns (default: 1000)")
    ap.add_argument(
        "--first-period",
        type=int,
        default=None,
        help="Optional duration in ns for the first state (initial minimum/settling period; defaults to --period)",
    )
    ap.add_argument(
        "--pin-dir",
        choices=["div", "mul"],
        default="div",
        help="3^K pin order from first to last input: 'div' (000,001,002,010..., default) or 'mul' (000,100,200,010...)",
    )
    ap.add_argument("--sim", action="store_true", help="Run OCEAN/Spectre verification on <cell>_tb")
    ap.add_argument("--display", choices=["v", "l"], default="v", help="Display mode: 'v' voltages (default), 'l' levels (0,1,2)")
    ap.add_argument("--print", dest="print_mode", choices=["t", "n"], default="n", help="Print format: 'n' normal (default), 't' table")
    args = ap.parse_args()

    lib_name = args.lib or detect_default_lib()
    inputs, outputs, power_pins, has_symbol = inspect_cell_pins(lib_name, args.cell)
    print(f"Inspected {lib_name}/{args.cell}: inputs={inputs}, outputs={outputs}, power={power_pins}, has_symbol={has_symbol}")
    build_tb_and_run(
        lib_name=lib_name,
        cell_name=args.cell,
        inputs=inputs,
        outputs=outputs,
        power_pins=power_pins,
        has_symbol=has_symbol,
        period_ns=args.period,
        first_period_ns=args.first_period,
        pin_dir=args.pin_dir,
        do_sim=args.sim,
        display=args.display,
        print_mode=args.print_mode,
    )


if __name__ == "__main__":
    main()
