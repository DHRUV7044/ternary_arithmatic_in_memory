# Resistor-Based Ternary Gates — Complete Characterization Report

**Technology:** `gpdk180` (180 nm CMOS, `VDD = 1.8 V`, `T = 27 °C`, `stat` corner)  
**Sizing:** 2:1 base inverter (`Wn = 400n`, `Wp = 800n`, `L = 180n`), scaled for series stacks.

## 1. Gate Index (Schematics, Waveforms, Delays)

| Gate | Type | Wn / Wp | R | Max `t_PLH` (ns) | Max `t_PHL` (ns) | Avg `t_pd` (ns) | Schematic | Waveform |
|---|---|---|---|---|---|---|---|---|
| `st_inverter` | Inverter | `400n` / `800n` | `1M / 1M` | 1.582 | 2.877 | 1.223 | [schematics/st_inverter.png](schematics/st_inverter.png) | [waveforms/st_inverter.png](waveforms/st_inverter.png) |
| `pt_inverter` | Inverter | `—` / `800n` | `383K` | 0.320 | 0.425 | 0.372 | [schematics/pt_inverter.png](schematics/pt_inverter.png) | [waveforms/pt_inverter.png](waveforms/pt_inverter.png) |
| `nt_inverter` | Inverter | `400n` / `—` | `89.46K` | -0.051 | 0.177 | 0.063 | [schematics/nt_inverter.png](schematics/nt_inverter.png) | [waveforms/nt_inverter.png](waveforms/nt_inverter.png) |
| `st_nand2` | NAND2 | `800n` / `800n` | `1M / 1M` | 8.973 | 5.632 | 3.777 | [schematics/st_nand2.png](schematics/st_nand2.png) | [waveforms/st_nand2.png](waveforms/st_nand2.png) |
| `pt_nand2` | NAND2 | `—` / `800n` | `383K` | 0.000 | 0.934 | 0.934 | [schematics/pt_nand2.png](schematics/pt_nand2.png) | [waveforms/pt_nand2.png](waveforms/pt_nand2.png) |
| `nt_nand2` | NAND2 | `800n` / `—` | `89.46K` | 0.547 | 0.277 | 0.360 | [schematics/nt_nand2.png](schematics/nt_nand2.png) | [waveforms/nt_nand2.png](waveforms/nt_nand2.png) |
| `st_nor2` | NOR2 | `400n` / `1.6u` | `1M / 1M` | -0.016 | 5.230 | 2.651 | [schematics/st_nor2.png](schematics/st_nor2.png) | [waveforms/st_nor2.png](waveforms/st_nor2.png) |
| `pt_nor2` | NOR2 | `—` / `1.6u` | `383K` | -0.015 | 0.897 | 0.592 | [schematics/pt_nor2.png](schematics/pt_nor2.png) | [waveforms/pt_nor2.png](waveforms/pt_nor2.png) |
| `nt_nor2` | NOR2 | `400n` / `—` | `89.46K` | 0.000 | 0.218 | 0.218 | [schematics/nt_nor2.png](schematics/nt_nor2.png) | [waveforms/nt_nor2.png](waveforms/nt_nor2.png) |
| `st_xor2` | XOR2 | `400n/800n` / `800n` | `1M / 1M` | 17.976 | 22.992 | 11.046 | [schematics/st_xor2.png](schematics/st_xor2.png) | [waveforms/st_xor2.png](waveforms/st_xor2.png) |
| `split_inv` | Split-Inv | `400n` / `800n` | `1M / 1M` | 1.807 | 0.189 | 0.559 | [schematics/split_inv.png](schematics/split_inv.png) | [waveforms/split_inv.png](waveforms/split_inv.png) |
| `add_div2` | Add/2 | `400n/800n` / `800n/1.6u` | `89.46K/383K/1M` | 3.984 | 16.706 | 6.529 | [schematics/add_div2.png](schematics/add_div2.png) | [waveforms/add_div2.png](waveforms/add_div2.png) |
| `st_or2` | OR2 | `400n` / `800n/1.6u` | `1M / 1M` | 10.434 | 0.941 | 5.819 | [schematics/st_or2.png](schematics/st_or2.png) | [waveforms/st_or2.png](waveforms/st_or2.png) |
| `pt_or2` | OR2 | `400n` / `800n` | `89.46K / 1M` | 0.466 | 0.000 | 0.466 | [schematics/pt_or2.png](schematics/pt_or2.png) | [waveforms/pt_or2.png](waveforms/pt_or2.png) |
| `nt_or2` | OR2 | `400n` / `800n/1.6u` | `383K / 1M` | 2.382 | 0.419 | 1.693 | [schematics/nt_or2.png](schematics/nt_or2.png) | [waveforms/nt_or2.png](waveforms/nt_or2.png) |
| `st_and2` | AND2 | `400n/800n` / `800n` | `1M / 1M` | 11.046 | 14.109 | 7.066 | [schematics/st_and2.png](schematics/st_and2.png) | [waveforms/st_and2.png](waveforms/st_and2.png) |
| `pt_and2` | AND2 | `400n/800n` / `800n` | `89.46K / 1M` | 0.499 | 1.012 | 0.664 | [schematics/pt_and2.png](schematics/pt_and2.png) | [waveforms/pt_and2.png](waveforms/pt_and2.png) |
| `nt_and2` | AND2 | `400n` / `800n` | `383K / 1M` | 2.299 | 0.000 | 2.299 | [schematics/nt_and2.png](schematics/nt_and2.png) | [waveforms/nt_and2.png](waveforms/nt_and2.png) |

## 2. Noise Margins (from DC VTC Unity-Gain Points `|dVout/dVin| = 1`)

- **`st_inverter`** (3-level VTC): `VIL1 = 0.252 V`, `VIH1 = 0.432 V`, `VIL2 = 1.260 V`, `VIH2 = 1.440 V` → **`NM_L = 0.171 V`**, **`NM_ML = 0.320 V`**, **`NM_MH = 0.445 V`**, **`NM_H = 0.307 V`** (min = **0.171 V**)
- **`pt_inverter`**: `VIL = 1.152 V`, `VIH = 1.404 V`, `VOL = 0.070 V`, `VOH = 1.679 V` → **`NM_L = 1.082 V`**, **`NM_H = 0.275 V`** (min = **0.275 V**)
- **`nt_inverter`**: `VIL = 0.360 V`, `VIH = 0.684 V`, `VOL = 0.153 V`, `VOH = 1.747 V` → **`NM_L = 0.207 V`**, **`NM_H = 1.063 V`** (min = **0.207 V**)

## 3. Verified Truth Tables

Full machine-readable truth tables are saved in [`truth_tables.csv`](truth_tables.csv).
