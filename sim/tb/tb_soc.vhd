--------------------------------------------------------------------------------
-- tb_soc.vhd: SoC completo con un modelo sencillo de la SDRAM (16 bits; CL y
-- longitud de rafaga segun el registro de modo). Resultado por los LED: 1 = PASA; (n<<1)|1 = falla el caso n.
--
-- EXTRA_LAT: ciclos de latencia de lectura añadidos a los de la hoja de datos.
--   0 = dato disponible en el flanco CL de la SDRAM (hoja de datos)
--   1 = un ciclo mas tarde, que es lo que supone sdram_controller.vhd
-- No comprueba tRCD, tRP, refresco, etc.
--------------------------------------------------------------------------------
library IEEE;
use IEEE.STD_LOGIC_1164.all;
use IEEE.NUMERIC_STD.all;
use STD.ENV.all;

entity tb_soc is
    generic (
        EXTRA_LAT  : integer := 0;
        MAX_CYCLES : integer := 100000
    );
end entity;

architecture sim of tb_soc is
    signal clk, rst_n : std_logic := '0';
    signal ledr : std_logic_vector(9 downto 0);
    signal sclk, cs, ras, cas, we, ldqm, udqm : std_logic;
    signal a  : std_logic_vector(12 downto 0);
    signal ba : std_logic_vector(1 downto 0);
    signal dq : std_logic_vector(15 downto 0) := (others => 'Z');
begin
    clk   <= not clk after 10 ns;
    rst_n <= '1' after 95 ns;

    dut : entity work.soc port map (
        I_clk_50 => clk, I_reset_n => rst_n, I_sw => (others => '0'), I_key => "11", O_ledr => ledr,
        O_hex0 => open, O_hex1 => open, O_hex2 => open, O_hex3 => open, O_hex4 => open, O_hex5 => open,
        O_vga_hs => open, O_vga_vs => open, O_vga_r => open, O_vga_g => open, O_vga_b => open,
        O_uart_tx => open, I_uart_rx => '1', I_joystick => (others => '1'),
        O_sdram_clk => sclk, O_sdram_cke => open, O_sdram_cs_n => cs, O_sdram_ras_n => ras,
        O_sdram_cas_n => cas, O_sdram_we_n => we, O_sdram_addr => a, O_sdram_ba => ba,
        O_sdram_ldqm => ldqm, O_sdram_udqm => udqm, IO_sdram_dq => dq);

    sdram : process (sclk)
        type bank_t is array (0 to 4095) of std_logic_vector(15 downto 0);
        type rows_t is array (0 to 3) of natural;
        variable mem : bank_t := (others => X"DEAD");
        variable row : rows_t := (others => 0);
        variable i   : natural;
        variable cmd : std_logic_vector(3 downto 0);
        variable cl, bl : positive := 1;
        variable j   : natural;
        variable t0  : time;
    begin
        if rising_edge(sclk) then
            cmd := cs & ras & cas & we;
            if cmd = "0000" then
                cl := to_integer(unsigned(a(6 downto 4)));
                bl := 2 ** to_integer(unsigned(a(2 downto 0)));
            elsif cmd = "0011" then
                row(to_integer(unsigned(ba))) := to_integer(unsigned(a));
            elsif cmd = "0101" or cmd = "0100" then
                -- 1 fila de cada banco basta para estas pruebas
                i := to_integer(unsigned(ba)) * 1024 + to_integer(unsigned(a(9 downto 0)));
                assert row(to_integer(unsigned(ba))) = 0 report "fila no modelada" severity failure;
                if cmd = "0100" then
                    if ldqm = '0' then mem(i)(7 downto 0)  := dq(7 downto 0);  end if;
                    if udqm = '0' then mem(i)(15 downto 8) := dq(15 downto 8); end if;
                    dq <= (others => 'Z');
                else
                    t0 := ((cl - 1 + EXTRA_LAT) * 20 ns) + 5.4 ns;      -- tAC
                    for k in 0 to bl - 1 loop
                        j := (i / bl) * bl + (i + k) mod bl;
                        dq <= transport mem(j) after t0 + k * 20 ns;
                    end loop;
                    dq <= transport (others => 'Z') after t0 + (bl * 20 ns) - 2.9 ns;  -- tOH
                end if;
            end if;
        end if;
    end process;

    process (clk)
        variable n : natural := 0;
    begin
        if rising_edge(clk) and rst_n = '1' then
            n := n + 1;
            if ledr(0) = '1' then
                if ledr = "0000000001" then report "RESULT PASS cycles=" & integer'image(n);
                else report "RESULT FAIL case=" & integer'image(to_integer(unsigned(ledr(9 downto 1)))); end if;
                finish;
            elsif n = MAX_CYCLES then
                report "RESULT TIMEOUT"; finish;
            end if;
        end if;
    end process;
end architecture;
