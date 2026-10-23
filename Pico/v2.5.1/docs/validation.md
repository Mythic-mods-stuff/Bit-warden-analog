# v2.5.1 validation

148 firmware tests passed, including all existing typing/focus cases and a new regression restricting next() to one argument. The same restriction reproduces the failure on the old v2.5 driver and passes on v2.5.1. Update shell syntax passed. No live SD data or firmware was modified. Companion v0.5 remains unchanged. Physical Pico confirmation is pending.

CircuitPython 10.0.0 sources: py/modbuiltins.c selects the one-argument next implementation when MICROPY_PY_BUILTINS_NEXT2 is false. py/mpconfig.h defaults that option to BASIC_FEATURES while the default ROM level is CORE_FEATURES. Neither py/circuitpy_mpconfig.h nor ports/raspberrypi/mpconfigport.h enables it.

https://github.com/adafruit/circuitpython/blob/10.0.0/py/modbuiltins.c
https://github.com/adafruit/circuitpython/blob/10.0.0/py/mpconfig.h
