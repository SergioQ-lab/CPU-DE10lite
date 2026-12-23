# Verificación en simulación

Banco de pruebas del núcleo RV32IM y del SoC. No necesita Quartus ni la placa.
Escrito con ayuda de Claude.

```sh
./run.py                    # todo
./run.py official rv32um-div
./run.py random 500
./run.py soc
SRC=/otra/carpeta/src ./run.py
```

Requisitos: `ghdl` (en el PATH, en `third_party/ghdl` o en la variable `GHDL`), `clang`, `lld`, `llvm` y
Python 3. La primera ejecución descarga los riscv-tests en una versión fija.

## Qué se comprueba

| Prueba | Contenido |
|---|---|
| `official` | riscv-tests oficiales: rv32ui, rv32um y rv32mi |
| `random` | Programas aleatorios. Cada escritura en registros se compara con `iss.py`, un modelo escrito a partir de la especificación |
| `soc` | SoC completo con un modelo de la SDRAM: lecturas sueltas, load-use, lecturas seguidas y escritura de un byte |

`official` y `random` se ejecutan dos veces: con memoria de 1 ciclo, como la BRAM, y con esperas de 0 a 7
ciclos en los datos (`I_dmem_busy`), como la SDRAM.

## Resultados con `stable` (3bddd40)

| Prueba | Sin esperas | Con esperas |
|---|---|---|
| rv32ui | 42/43 | 41/43 |
| rv32um | 8/8 | 8/8 |
| rv32mi | 9/16 | 9/16 |
| Aleatorios | 100/100 | 8/100 |
| SoC + SDRAM | | falla |

Con `arreglos/nucleo.patch`: rv32ui 42/43 y aleatorios 100/100 también con esperas. El SoC sigue fallando.

Ocho tests oficiales fallan por funciones que el núcleo no implementa. `run.py` los marca como previstos y
explica cada uno: accesos desalineados y sus excepciones, PMP, `mstatus.MPP` y los bits [1:0] de la instrucción.

## Errores encontrados

1. **CSR y trampas repetidos** (núcleo). Si EX se detiene por la SDRAM, la escritura del CSR o la entrada en la
   trampa se repite cada ciclo.
2. **Accesos fantasma** (núcleo). `O_dmem_addr` lleva el resultado de la ALU aunque no haya load/store. Un valor
   `0x2xxx_xxxx` lanza una lectura de SDRAM y, tras un `mret`, puede ejecutar dos veces la misma instrucción.
3. **Dato de lectura no retenido** (núcleo). Con dos lecturas de SDRAM seguidas, la primera puede recibir el dato
   de la segunda. Se ve en `experimental`.
4. **La lectura de SDRAM no espera** (`stable`, `soc.vhd` y `sdram_controller.vhd`). `busy` sube un ciclo tarde y
   la CPU recoge el dato anterior. `experimental` ya reescribió esta parte.
5. **Escritura repetida** (`experimental`, `dcache.vhd`). `wr_en` sigue alto un ciclo tras `done`; el controlador
   repite la escritura y su `done` cierra la lectura siguiente antes de tiempo.

`arreglos/nucleo.patch` corrige 1, 2 y 3 y sirve en las dos ramas. `arreglos/dcache-experimental.patch` corrige 5.
No están aplicados. Se aplican con `git apply sim/arreglos/<nombre>.patch`.

## Pendiente de comprobar en la placa

El controlador captura el dato de la SDRAM un ciclo más tarde de lo que indica CL=2. Con los dos parches,
`experimental` pasa `soc` si la SDRAM tarda ese ciclo de más y falla con la latencia de la hoja de datos.
La simulación no puede decidir cuál de las dos ocurre en la placa.

## Qué no se comprueba

VGA, UART, MMIO, interrupciones, tiempos de la SDRAM (tRCD, tRP, refresco) ni la frecuencia máxima.
