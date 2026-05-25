// OpenBeken example for bulbs using BP5758D LED driver.
// TODO_MEDIR: confirm DAT/CLK pins by chip traces.
// Some A60 BK7231N bulbs use DAT on P7 and CLK on P8, but do not assume.

ClearIO
backlog SetPinRole 7 BP5758D_DAT; SetPinChannel 7 1
backlog SetPinRole 8 BP5758D_CLK; SetPinChannel 8 1
startDriver BP5758D

// RGBCW channel order. Change after testing colors.
BP5758D_Map 0 1 2 3 4

// Force RGBCW/RGBCCT UI when needed.
SetFlag 4 1

// Safe defaults.
backlog led_enableAll 1; led_dimmer 50; led_temperature 500

