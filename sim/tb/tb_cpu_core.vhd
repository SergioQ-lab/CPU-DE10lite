--------------------------------------------------------------------------------
-- tb_cpu_core.vhd
--
-- Banco de pruebas del nucleo (cpu_core.vhd sin modificar) con una memoria
-- unificada de 1 ciclo de latencia, como la BRAM del SoC.
--
--   0x0000_0000  RAM
--   0x2000_0000  la misma RAM, pero con esperas (ocupa el lugar de la SDRAM)
--   0xF000_0000  "tohost": escribir 1 = PASA; (n<<1)|1 = falla el caso n
--
-- STALLS: espera maxima, en ciclos, de los accesos a 0x2000_0000. Como en el
-- SoC, busy solo se activa si la direccion en MEM es de esa zona. Contrato: con
-- busy='1' la peticion sigue pendiente y rdata no cambia hasta que busy baja.
--
-- TRACE_FILE: una linea "rd valor" por cada escritura en el banco de
-- registros, para compararla con el modelo de referencia (iss.py).
--------------------------------------------------------------------------------
library IEEE;
use IEEE.STD_LOGIC_1164.all;
use IEEE.NUMERIC_STD.all;
use STD.TEXTIO.all;
use STD.ENV.all;

library work;
use work.riscv_pkg.all;

entity tb_cpu_core is
    generic (
        HEX_FILE   : string;
        TRACE_FILE : string  := "";
        STALLS     : integer := 0;       -- espera maxima, en ciclos
        MEM_WORDS  : integer := 65536;
        MAX_CYCLES : integer := 200000
    );
end entity tb_cpu_core;

architecture sim of tb_cpu_core is
    type mem_t is array (0 to MEM_WORDS - 1) of word_t;

    impure function load_hex return mem_t is
        file f     : text open read_mode is HEX_FILE;
        variable l : line;
        variable m : mem_t := (others => (others => '0'));
        variable i : natural := 0;
        variable w : word_t;
    begin
        while not endfile(f) loop
            readline(f, l);
            hread(l, w);
            m(i) := w;
            i := i + 1;
        end loop;
        return m;
    end function;

    signal clk     : std_logic := '0';
    signal reset   : std_logic := '1';
    signal i_addr, i_data, d_addr, d_wdata, d_rdata : word_t := (others => '0');
    signal d_we, d_busy : std_logic := '0';
    signal d_be    : std_logic_vector(3 downto 0);
    signal wait_n  : integer := 0;
    signal cycles  : integer := 0;
    signal retired : integer := 0;
begin
    clk   <= not clk after 10 ns;          -- 50 MHz
    reset <= '0' after 95 ns;

    dut : entity work.cpu_core port map (
        I_clk => clk, I_reset => reset,
        O_imem_addr => i_addr, I_imem_data => i_data,
        O_dmem_addr => d_addr, O_dmem_wdata => d_wdata, O_dmem_we => d_we,
        O_dmem_be => d_be, I_dmem_rdata => d_rdata, I_dmem_busy => d_busy,
        I_irq => '0', O_dbg_pc => open);

    d_busy <= '1' when wait_n > 0 and d_addr(31 downto 28) = X"2" else '0';

    mem_proc : process (clk)
        variable mem  : mem_t := load_hex;
        variable idx  : natural;
        variable lfsr : unsigned(15 downto 0) := X"ACE1";
        variable code : integer;
    begin
        if rising_edge(clk) then
            if is_x(i_addr) then
                i_data <= (others => 'X');
            else
                i_data <= mem(to_integer(unsigned(i_addr(31 downto 2))) mod MEM_WORDS);
            end if;

            if reset = '0' then
                cycles <= cycles + 1;
                if cycles >= MAX_CYCLES then
                    report "RESULT TIMEOUT" severity note;
                    finish;
                end if;

                if d_busy = '1' then
                    wait_n <= wait_n - 1;
                else
                    if d_we = '1' and d_addr = X"F0000000" then
                        code := to_integer(unsigned(d_wdata(30 downto 0)));
                        if code = 1 then
                            report "RESULT PASS cycles=" & integer'image(cycles)
                                 & " retired=" & integer'image(retired) severity note;
                        else
                            report "RESULT FAIL case=" & integer'image(code / 2) severity note;
                        end if;
                        finish;
                    end if;
                    idx := to_integer(unsigned(d_addr(31 downto 2))) mod MEM_WORDS;
                    d_rdata <= mem(idx);
                    if d_we = '1' then
                        for b in 0 to 3 loop
                            if d_be(b) = '1' then
                                mem(idx)(8*b + 7 downto 8*b) := d_wdata(8*b + 7 downto 8*b);
                            end if;
                        end loop;
                    end if;
                    if STALLS > 0 and d_addr(31 downto 28) = X"2" then
                        lfsr := lfsr(14 downto 0) &
                                (lfsr(15) xor lfsr(13) xor lfsr(12) xor lfsr(10));
                        wait_n <= to_integer(lfsr(9 downto 2)) mod (STALLS + 1);
                    end if;
                end if;
            end if;
        end if;
    end process;

    monitor : process (clk)
        alias rf_we    is << signal .tb_cpu_core.dut.rf_we : std_logic >>;
        alias rf_rd    is << signal .tb_cpu_core.dut.rf_rd : std_logic_vector(4 downto 0) >>;
        alias rf_wdata is << signal .tb_cpu_core.dut.rf_wdata : word_t >>;
        alias ex_valid is << signal .tb_cpu_core.dut.alu_inst.I_valid : std_logic >>;
        alias ex_stall is << signal .tb_cpu_core.dut.h_stall_id_ex : std_logic >>;
        file f      : text;
        variable l  : line;
        variable op : boolean := false;
    begin
        if TRACE_FILE /= "" and not op then
            file_open(f, TRACE_FILE, write_mode);
            op := true;
        end if;
        if rising_edge(clk) and reset = '0' then
            if ex_valid = '1' and ex_stall = '0' then
                retired <= retired + 1;
            end if;
            -- con la etapa WB detenida solo cuenta el valor final
            if op and rf_we = '1' and rf_rd /= "00000" and d_busy = '0' then
                write(l, integer'image(to_integer(unsigned(rf_rd))) & " " & to_hstring(rf_wdata));
                writeline(f, l);
            end if;
        end if;
    end process;
end architecture sim;
