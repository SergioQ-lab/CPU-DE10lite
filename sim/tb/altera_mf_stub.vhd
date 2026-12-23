--------------------------------------------------------------------------------
-- altera_mf_stub.vhd: sustituto de simulacion de altsyncram (doble puerto, un
-- reloj, latencia 1, OLD_DATA). Solo cubre lo que usa este SoC. Si init_file no
-- es "UNUSED" carga "program.hex" del directorio de trabajo, no el MIF.
--------------------------------------------------------------------------------
library IEEE;
use IEEE.STD_LOGIC_1164.all;

package altera_mf_components is
    component altsyncram is
        generic (
            operation_mode, init_file, init_file_layout, address_reg_b, indata_reg_b,
            wrcontrol_wraddress_reg_b, byteena_reg_b, outdata_reg_a, outdata_reg_b,
            read_during_write_mode_port_a, read_during_write_mode_port_b,
            read_during_write_mode_mixed_ports, ram_block_type, intended_device_family,
            lpm_type : string := "UNUSED";
            width_a, widthad_a, numwords_a, width_b, widthad_b, numwords_b,
            width_byteena_a, width_byteena_b, byte_size : integer := 1
        );
        port (
            clock0    : in  std_logic;
            address_a : in  std_logic_vector(widthad_a-1 downto 0);
            wren_a    : in  std_logic;
            byteena_a : in  std_logic_vector(width_byteena_a-1 downto 0);
            data_a    : in  std_logic_vector(width_a-1 downto 0);
            q_a       : out std_logic_vector(width_a-1 downto 0);
            address_b : in  std_logic_vector(widthad_b-1 downto 0);
            wren_b    : in  std_logic;
            byteena_b : in  std_logic_vector(width_byteena_b-1 downto 0);
            data_b    : in  std_logic_vector(width_b-1 downto 0);
            q_b       : out std_logic_vector(width_b-1 downto 0)
        );
    end component;
end package;

library IEEE;
use IEEE.STD_LOGIC_1164.all;
use IEEE.NUMERIC_STD.all;
use STD.TEXTIO.all;

entity altsyncram is
    generic (
        operation_mode, init_file, init_file_layout, address_reg_b, indata_reg_b,
        wrcontrol_wraddress_reg_b, byteena_reg_b, outdata_reg_a, outdata_reg_b,
        read_during_write_mode_port_a, read_during_write_mode_port_b,
        read_during_write_mode_mixed_ports, ram_block_type, intended_device_family,
        lpm_type : string := "UNUSED";
        width_a, widthad_a, numwords_a, width_b, widthad_b, numwords_b,
        width_byteena_a, width_byteena_b, byte_size : integer := 1
    );
    port (
        clock0    : in  std_logic;
        address_a : in  std_logic_vector(widthad_a-1 downto 0);
        wren_a    : in  std_logic;
        byteena_a : in  std_logic_vector(width_byteena_a-1 downto 0);
        data_a    : in  std_logic_vector(width_a-1 downto 0);
        q_a       : out std_logic_vector(width_a-1 downto 0);
        address_b : in  std_logic_vector(widthad_b-1 downto 0);
        wren_b    : in  std_logic;
        byteena_b : in  std_logic_vector(width_byteena_b-1 downto 0);
        data_b    : in  std_logic_vector(width_b-1 downto 0);
        q_b       : out std_logic_vector(width_b-1 downto 0)
    );
end entity;

architecture sim of altsyncram is
    type mem_t is array (0 to numwords_a-1) of std_logic_vector(31 downto 0);
    impure function init return mem_t is
        file f     : text;
        variable l : line;
        variable m : mem_t := (others => (others => '0'));
        variable i : natural := 0;
        variable w : std_logic_vector(31 downto 0);
    begin
        if init_file /= "UNUSED" then
            file_open(f, "program.hex", read_mode);
            while not endfile(f) loop
                readline(f, l); hread(l, w); m(i) := w; i := i + 1;
            end loop;
        end if;
        return m;
    end function;
begin
    process (clock0)
        variable mem : mem_t := init;
        variable i   : natural;
    begin
        if rising_edge(clock0) then
            if not is_x(address_a) then q_a <= mem(to_integer(unsigned(address_a))); end if;
            if not is_x(address_b) then
                i := to_integer(unsigned(address_b));
                q_b <= mem(i);
                if wren_b = '1' then
                    for b in 0 to 3 loop
                        if byteena_b(b) = '1' then
                            mem(i)(8*b+7 downto 8*b) := data_b(8*b+7 downto 8*b);
                        end if;
                    end loop;
                end if;
            end if;
        end if;
    end process;
end architecture;
