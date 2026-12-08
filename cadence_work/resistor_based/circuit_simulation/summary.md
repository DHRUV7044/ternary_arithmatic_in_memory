# Resistor-Based Ternary Gates (gpdk180, 2:1 Inverter Sized) — Characterization Summary

## 1. Gate Sizing & Propagation Delay Summary

| Gate | Type | Wn | Wp | R | Max t_PLH (ns) | Max t_PHL (ns) | Avg t_pd (ns) | Waveform |
|---|---|---|---|---|---|---|---|---|
| `st_inverter` | Inverter | `400n` | `800n` | `1M / 1M` | 1.582 | 2.877 | 1.223 | [waveforms/st_inverter.png](waveforms/st_inverter.png) |
| `pt_inverter` | Inverter | `—` | `800n` | `383K` | 0.320 | 0.425 | 0.372 | [waveforms/pt_inverter.png](waveforms/pt_inverter.png) |
| `nt_inverter` | Inverter | `400n` | `—` | `89.46K` | -0.051 | 0.177 | 0.063 | [waveforms/nt_inverter.png](waveforms/nt_inverter.png) |
| `st_nand2` | NAND2 | `800n` | `800n` | `1M / 1M` | 8.973 | 5.632 | 3.777 | [waveforms/st_nand2.png](waveforms/st_nand2.png) |
| `pt_nand2` | NAND2 | `—` | `800n` | `383K` | 0.000 | 0.934 | 0.934 | [waveforms/pt_nand2.png](waveforms/pt_nand2.png) |
| `nt_nand2` | NAND2 | `800n` | `—` | `89.46K` | 0.547 | 0.277 | 0.360 | [waveforms/nt_nand2.png](waveforms/nt_nand2.png) |
| `st_nor2` | NOR2 | `400n` | `1.6u` | `1M / 1M` | -0.016 | 5.230 | 2.651 | [waveforms/st_nor2.png](waveforms/st_nor2.png) |
| `pt_nor2` | NOR2 | `—` | `1.6u` | `383K` | -0.015 | 0.897 | 0.592 | [waveforms/pt_nor2.png](waveforms/pt_nor2.png) |
| `nt_nor2` | NOR2 | `400n` | `—` | `89.46K` | 0.000 | 0.218 | 0.218 | [waveforms/nt_nor2.png](waveforms/nt_nor2.png) |
| `st_xor2` | XOR2 | `400n/800n` | `800n` | `1M / 1M` | 17.976 | 22.992 | 11.046 | [waveforms/st_xor2.png](waveforms/st_xor2.png) |
| `split_inv` | Split-Inv | `400n` | `800n` | `1M / 1M` | 1.807 | 0.189 | 0.559 | [waveforms/split_inv.png](waveforms/split_inv.png) |
| `add_div2` | Add/2 | `400n/800n` | `800n/1.6u` | `89.46K/383K/1M` | 3.984 | 16.706 | 6.529 | [waveforms/add_div2.png](waveforms/add_div2.png) |
| `st_or2` | OR2 | `400n` | `800n/1.6u` | `1M / 1M` | 10.434 | 0.941 | 5.819 | [waveforms/st_or2.png](waveforms/st_or2.png) |
| `pt_or2` | OR2 | `400n` | `800n` | `89.46K / 1M` | 0.466 | 0.000 | 0.466 | [waveforms/pt_or2.png](waveforms/pt_or2.png) |
| `nt_or2` | OR2 | `400n` | `800n/1.6u` | `383K / 1M` | 2.382 | 0.419 | 1.693 | [waveforms/nt_or2.png](waveforms/nt_or2.png) |
| `st_and2` | AND2 | `400n/800n` | `800n` | `1M / 1M` | 11.046 | 14.109 | 7.066 | [waveforms/st_and2.png](waveforms/st_and2.png) |
| `pt_and2` | AND2 | `400n/800n` | `800n` | `89.46K / 1M` | 0.499 | 1.012 | 0.664 | [waveforms/pt_and2.png](waveforms/pt_and2.png) |
| `nt_and2` | AND2 | `400n` | `800n` | `383K / 1M` | 2.299 | 0.000 | 2.299 | [waveforms/nt_and2.png](waveforms/nt_and2.png) |

## 2. Per-Transition Delay Breakdown

### `st_inverter`
- Steady-state levels: `0->1.800V | 0.9->0.898V | 1.8->0.000V`
  - Edge @ 100 ns (1.8→0.9V, `HL`): **0.121 ns**
  - Edge @ 200 ns (0.9→-0.0V, `HL`): **2.877 ns**
  - Edge @ 300 ns (0.0→0.9V, `LH`): **0.311 ns**
  - Edge @ 400 ns (0.9→1.8V, `LH`): **1.582 ns**

### `pt_inverter`
- Steady-state levels: `0->1.785V | 0.9->1.764V | 1.8->0.000V`
  - Edge @ 200 ns (1.8→0.0V, `HL`): **0.425 ns**
  - Edge @ 300 ns (0.0→1.8V, `LH`): **0.320 ns**

### `nt_inverter`
- Steady-state levels: `0->1.800V | 0.9->0.054V | 1.8->0.023V`
  - Edge @ 100 ns (1.8→0.1V, `HL`): **0.177 ns**
  - Edge @ 400 ns (0.1→1.8V, `LH`): **-0.051 ns**

### `st_nand2`
- Steady-state levels: `1.800V | 1.800V | 1.800V | 1.798V | 0.900V | 0.898V | 1.797V | 0.898V | 0.000V`
  - Edge @ 400 ns (1.8→0.9V, `HL`): **0.261 ns**
  - Edge @ 600 ns (0.9→1.8V, `LH`): **8.973 ns**
  - Edge @ 700 ns (1.8→0.9V, `HL`): **0.242 ns**
  - Edge @ 800 ns (0.9→0.0V, `HL`): **5.632 ns**

### `pt_nand2`
- Steady-state levels: `1.793V | 1.790V | 1.785V | 1.790V | 1.782V | 1.764V | 1.785V | 1.764V | 0.000V`
  - Edge @ 800 ns (1.8→0.0V, `HL`): **0.934 ns**

### `nt_nand2`
- Steady-state levels: `1.800V | 1.800V | 1.800V | 1.800V | 0.062V | 0.044V | 1.800V | 0.043V | 0.026V`
  - Edge @ 400 ns (1.8→0.1V, `HL`): **0.277 ns**
  - Edge @ 600 ns (0.0→1.8V, `LH`): **0.547 ns**
  - Edge @ 700 ns (1.8→0.0V, `HL`): **0.256 ns**

### `st_nor2`
- Steady-state levels: `1.800V | 0.899V | 0.000V | 0.899V | 0.897V | 0.000V | 0.006V | 0.000V | 0.000V`
  - Edge @ 100 ns (1.8→0.9V, `HL`): **0.178 ns**
  - Edge @ 200 ns (0.9→0.0V, `HL`): **5.230 ns**
  - Edge @ 300 ns (0.0→0.9V, `LH`): **-0.016 ns**
  - Edge @ 500 ns (0.9→0.0V, `HL`): **5.212 ns**

### `pt_nor2`
- Steady-state levels: `1.785V | 1.774V | 0.000V | 1.774V | 1.762V | 0.000V | 0.001V | 0.000V | 0.000V`
  - Edge @ 200 ns (1.8→0.0V, `HL`): **0.896 ns**
  - Edge @ 300 ns (0.0→1.8V, `LH`): **-0.015 ns**
  - Edge @ 500 ns (1.8→0.0V, `HL`): **0.897 ns**

### `nt_nor2`
- Steady-state levels: `1.800V | 0.054V | 0.023V | 0.054V | 0.026V | 0.016V | 0.023V | 0.016V | 0.012V`
  - Edge @ 100 ns (1.8→0.1V, `HL`): **0.218 ns**

### `st_xor2`
- Steady-state levels: `0.000V | 0.898V | 1.797V | 0.898V | 0.900V | 0.898V | 1.800V | 0.898V | 0.008V`
  - Edge @ 100 ns (0.0→0.9V, `LH`): **2.188 ns**
  - Edge @ 200 ns (0.9→1.8V, `LH`): **17.976 ns**
  - Edge @ 300 ns (1.8→0.9V, `HL`): **1.740 ns**
  - Edge @ 600 ns (0.9→1.8V, `LH`): **17.897 ns**
  - Edge @ 700 ns (1.8→0.9V, `HL`): **3.481 ns**
  - Edge @ 800 ns (0.9→0.0V, `HL`): **22.992 ns**

### `split_inv`
- Steady-state levels: `1.800V | 0.900V | 0.899V | 1.800V | 0.898V | 0.897V | 1.131V | -0.000V | 0.000V`
  - Edge @ 100 ns (1.8→0.9V, `HL`): **0.120 ns**
  - Edge @ 300 ns (0.9→1.8V, `LH`): **1.807 ns**
  - Edge @ 400 ns (1.8→0.9V, `HL`): **0.119 ns**
  - Edge @ 700 ns (1.1→-0.0V, `HL`): **0.189 ns**

### `add_div2`
- Steady-state levels: `0.000V | 0.000V | 0.899V | 0.000V | 0.899V | 0.899V | 0.899V | 0.899V | 1.800V`
  - Edge @ 200 ns (0.0→0.9V, `LH`): **3.120 ns**
  - Edge @ 300 ns (0.9→0.0V, `HL`): **16.706 ns**
  - Edge @ 400 ns (0.0→0.9V, `LH`): **2.307 ns**
  - Edge @ 800 ns (0.9→1.8V, `LH`): **3.984 ns**

### `st_or2`
- Steady-state levels: `0.000V | 0.898V | 1.800V | 0.898V | 0.898V | 1.800V | 1.800V | 1.800V | 1.800V`
  - Edge @ 100 ns (0.0→0.9V, `LH`): **1.473 ns**
  - Edge @ 200 ns (0.9→1.8V, `LH`): **10.427 ns**
  - Edge @ 300 ns (1.8→0.9V, `HL`): **0.941 ns**
  - Edge @ 500 ns (0.9→1.8V, `LH`): **10.434 ns**

### `pt_or2`
- Steady-state levels: `0.000V | 1.800V | 1.800V | 1.800V | 1.800V | 1.800V | 1.800V | 1.800V | 1.800V`
  - Edge @ 100 ns (0.0→1.8V, `LH`): **0.466 ns**

### `nt_or2`
- Steady-state levels: `0.000V | 0.000V | 1.800V | 0.000V | 0.000V | 1.800V | 1.800V | 1.800V | 1.800V`
  - Edge @ 200 ns (0.0→1.8V, `LH`): **2.382 ns**
  - Edge @ 300 ns (1.8→0.0V, `HL`): **0.419 ns**
  - Edge @ 500 ns (0.0→1.8V, `LH`): **2.279 ns**

### `st_and2`
- Steady-state levels: `0.000V | 0.000V | 0.000V | 0.000V | 0.898V | 0.898V | 0.000V | 0.898V | 1.800V`
  - Edge @ 400 ns (0.0→0.9V, `LH`): **1.558 ns**
  - Edge @ 600 ns (0.9→0.0V, `HL`): **14.109 ns**
  - Edge @ 700 ns (0.0→0.9V, `LH`): **1.553 ns**
  - Edge @ 800 ns (0.9→1.8V, `LH`): **11.046 ns**

### `pt_and2`
- Steady-state levels: `0.000V | 0.000V | 0.000V | 0.000V | 1.800V | 1.800V | -0.000V | 1.800V | 1.800V`
  - Edge @ 400 ns (0.0→1.8V, `LH`): **0.499 ns**
  - Edge @ 600 ns (1.8→-0.0V, `HL`): **1.012 ns**
  - Edge @ 700 ns (-0.0→1.8V, `LH`): **0.482 ns**

### `nt_and2`
- Steady-state levels: `0.000V | 0.000V | 0.000V | 0.000V | 0.000V | 0.000V | 0.000V | 0.000V | 1.800V`
  - Edge @ 800 ns (0.0→1.8V, `LH`): **2.299 ns**

