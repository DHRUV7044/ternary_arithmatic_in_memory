// Example Ternary Verilog file for ternary_gen.py
// Precedence: inv > and > or > nand > nor > xor, and st > pt > nt
// So `sti a ptnand b` parses as `ptnand(sti(a), b)`.

module demo_eq_gate(input a, input b, output y);
    assign y = sti a ptnand b;
endmodule
