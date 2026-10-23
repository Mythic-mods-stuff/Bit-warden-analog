import board
import busio
import time
import digitalio
import rotaryio


# ============================================================
# I2C LCD
# ============================================================

# Keep the same I2C configuration as your known-working code
i2c = busio.I2C(board.GP1, board.GP0)

LCD_ADDR = 0x27

LCD_RS = 0x01
LCD_EN = 0x04
LCD_BACKLIGHT = 0x08


def write_expander(data):
    while not i2c.try_lock():
        pass

    try:
        i2c.writeto(LCD_ADDR, bytes([data]))
    finally:
        i2c.unlock()


def pulse_enable(data):
    write_expander(data | LCD_EN)
    time.sleep(0.000001)
    write_expander(data & ~LCD_EN)
    time.sleep(0.00005)


def write4bits(data):
    data |= LCD_BACKLIGHT
    write_expander(data)
    pulse_enable(data)


def lcd_command(command):
    high = command & 0xF0
    low = (command << 4) & 0xF0

    write4bits(high)
    write4bits(low)


def lcd_data(data):
    high = (data & 0xF0) | LCD_RS
    low = ((data << 4) & 0xF0) | LCD_RS

    write4bits(high)
    write4bits(low)


def lcd_init():
    time.sleep(0.05)

    write4bits(0x30)
    time.sleep(0.005)

    write4bits(0x30)
    time.sleep(0.005)

    write4bits(0x30)
    time.sleep(0.001)

    write4bits(0x20)
    time.sleep(0.001)

    lcd_command(0x28)
    lcd_command(0x08)

    lcd_command(0x01)
    time.sleep(0.002)

    lcd_command(0x06)
    lcd_command(0x0C)

    write_expander(LCD_BACKLIGHT)


def lcd_set_cursor(column, row):
    addresses = [0x00, 0x40, 0x14, 0x54]
    lcd_command(0x80 | (addresses[row] + column))


def lcd_print(text):
    for char in text:
        lcd_data(ord(char))


def lcd_clear_line(row):
    lcd_set_cursor(0, row)
    lcd_print(" " * 20)


# ============================================================
# Rotary Encoder
# ============================================================

# CLK -> GP2 / physical pin 4
# DT  -> GP3 / physical pin 5
# SW  -> GP4 / physical pin 6

encoder = rotaryio.IncrementalEncoder(board.GP2, board.GP3)

button = digitalio.DigitalInOut(board.GP4)
button.direction = digitalio.Direction.INPUT
button.pull = digitalio.Pull.UP


# ============================================================
# Display
# ============================================================

def display_number(number):

    lcd_clear_line(0)
    lcd_set_cursor(0, 0)
    lcd_print("Number:")

    text = str(number)
    column = (20 - len(text)) // 2

    lcd_clear_line(1)
    lcd_set_cursor(column, 1)
    lcd_print(text)

    lcd_clear_line(2)
    lcd_set_cursor(0, 2)
    lcd_print("Turn: increase/decr")

    lcd_clear_line(3)
    lcd_set_cursor(0, 3)
    lcd_print("Press: reset to 0")


# ============================================================
# Start
# ============================================================

lcd_init()

number = 0
last_position = encoder.position

display_number(number)

last_button_state = button.value
last_button_time = time.monotonic()


# ============================================================
# Main Loop
# ============================================================

while True:

    # Read rotary encoder
    position = encoder.position

    if position != last_position:

        number += position - last_position

        last_position = position

        display_number(number)


    # Read push button
    current_button_state = button.value
    current_time = time.monotonic()

    # Button is active LOW.
    # Detect a new press.

    if (
        last_button_state
        and not current_button_state
        and (current_time - last_button_time) > 0.15
    ):

        number = 0

        display_number(number)

        last_button_time = current_time


    last_button_state = current_button_state

    time.sleep(0.005)
