# Ternary HDL (`.thdl`) Language Specification

**Compiler:** `thdlc` (or `ternary_gen`) located at `cadence_work/tools/ternary_gen.py`

## 1. Syntax

### Native `.thdl` Gate Block
```thdl
gate my_gate(in a, in b -> out y) {
    y = sti a ptnand b;
}
```
- Multi-output & hierarchical:
```thdl
gate helper_inv(in x -> out y) {
    y = sti x;
}

gate top_block(in a, in b -> out y1, out y2) {
    y1 = helper_inv(a);
    y2 = a stand b;
}
```
*(Also supports Verilog-style `module name(input a, input b, output y); assign y = ...; endmodule`.)*

## 2. Operators & Precedence
- **Unary (`inv`):** `sti`, `pti`, `nti`
- **Binary:** `stand`, `ptand`, `ntand`, `stor`, `ptor`, `ntor`, `stnand`, `ptnand`, `ntnand`, `stnor`, `ptnor`, `ntnor`, `stxor`
- **Precedence (highest → lowest):**
  1. `inv` > `and` > `or` > `nand` > `nor` > `xor`
  2. `st` > `pt` > `nt`
  3. Parentheses `(...)` override precedence.

## 3. CLI Usage (works anywhere inside `cadence_work/`)
```bash
thdlc my_design.thdl --lib-path /path/to/my_lib --sim --export
```
- `--lib <name>`: Target Cadence library name (auto-detected from `cwd` if omitted).
- `--lib-path <dir>`: Custom directory path for target library (auto-registered in `cds.lib` and initialized with OpenAccess metadata).
- `--gate-lib <name>`: Source library for primitive gates (default: `resistor_based_gates_180nm_v1`).
- `--sim`: Runs `tran` simulation from `config` view across all $3^K$ input states.
- `--export`: Exports white-background Cadence schematic & 1-signal-per-row ViVA waveform PNGs.
