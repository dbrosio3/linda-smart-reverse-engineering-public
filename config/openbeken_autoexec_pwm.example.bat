// OpenBeken example for direct 5-channel PWM RGBCCT.
// TODO_MEDIR: replace pins/channels with the real board mapping.
// Typical BK72xx PWM-capable pins: 6, 7, 8, 9, 24, 26.

ClearIO
backlog SetPinRole 7 PWM;  SetPinChannel 7 1
backlog SetPinRole 8 PWM;  SetPinChannel 8 2
backlog SetPinRole 9 PWM;  SetPinChannel 9 3
backlog SetPinRole 24 PWM; SetPinChannel 24 4
backlog SetPinRole 26 PWM; SetPinChannel 26 5

// Force RGBCW/RGBCCT UI when needed.
SetFlag 4 1

// Safe defaults.
backlog led_enableAll 1; led_dimmer 50; led_temperature 500

