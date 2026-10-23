
import board
import busio
import time
import digitalio
import rotaryio
import sdcardio
import storage
import os
import traceback

# ---------- LCD: known-working driver ----------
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
    write4bits(command & 0xF0)
    write4bits((command << 4) & 0xF0)


def lcd_data(data):
    write4bits((data & 0xF0) | LCD_RS)
    write4bits(((data << 4) & 0xF0) | LCD_RS)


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


def show_screen(lines):
    # Preserve the working line-by-line LCD update technique.
    for row in range(4):
        text = str(lines[row])[:20] if row < len(lines) else ""
        lcd_clear_line(row)
        lcd_set_cursor(0, row)
        lcd_print(text)


# ---------- Rotary encoder ----------
encoder = rotaryio.IncrementalEncoder(board.GP2, board.GP3)

button = digitalio.DigitalInOut(board.GP4)
button.direction = digitalio.Direction.INPUT
button.pull = digitalio.Pull.UP

# ---------- SD card ----------
sd_ready = False
sd_error = ""

try:
    spi = busio.SPI(
        clock=board.GP10,
        MOSI=board.GP11,
        MISO=board.GP12
    )

    sd = sdcardio.SDCard(
        spi,
        board.GP13,
        baudrate=1000000
    )

    vfs = storage.VfsFat(sd)
    storage.mount(vfs, "/sd")
    sd_ready = True

    print("SD card mounted.")
    print("Existing files:", os.listdir("/sd"))

except Exception as error:
    sd_error = repr(error)
    print("SD INITIALIZATION FAILED:", sd_error)
    traceback.print_exception(error)


# ---------- Number selection ----------
number = 0
last_position = encoder.position

MIN_NUMBER = 0
MAX_NUMBER = 999

button_was_pressed = False
last_button_change = 0.0
DEBOUNCE = 0.05

status = "Click to save"
status_until = 0.0


def draw_screen():
    show_screen([
        "SD NUMBER TEST",
        "Number: " + str(number),
        "File: " + str(number) + ".txt",
        status
    ])


def set_status(message, duration=2.0):
    global status, status_until
    status = message
    status_until = time.monotonic() + duration
    draw_screen()


def save_number():
    if not sd_ready:
        set_status("SD not available", 3.0)
        print("Cannot save: SD is not mounted.")
        return

    value = str(number)
    filename = "/sd/" + value + ".txt"

    try:
        # A repeated number overwrites its existing file.
        with open(filename, "w") as file:
            file.write(value)

        # Verify by reading the file back.
        with open(filename, "r") as file:
            saved = file.read()

        if saved == value:
            print("PASS:", filename, "contains", repr(saved))
            set_status("Saved " + value + ".txt")
        else:
            print("VERIFY FAILED:", repr(saved))
            set_status("VERIFY FAILED", 3.0)

    except Exception as error:
        print("SAVE FAILED:", repr(error))
        traceback.print_exception(error)
        set_status("Save failed - see Shell", 3.0)


def handle_rotation():
    global number, last_position

    position = encoder.position
    movement = position - last_position

    if movement:
        last_position = position
        number = (number + movement) % (MAX_NUMBER + 1)
        draw_screen()


def handle_button():
    global button_was_pressed, last_button_change

    now = time.monotonic()
    pressed = not button.value

    if now - last_button_change < DEBOUNCE:
        return

    if pressed and not button_was_pressed:
        button_was_pressed = True
        last_button_change = now

    elif not pressed and button_was_pressed:
        button_was_pressed = False
        last_button_change = now
        save_number()


# ---------- Start ----------
lcd_init()
draw_screen()

if not sd_ready:
    set_status("SD init failed", 3.0)

while True:
    handle_rotation()
    handle_button()

    if status_until and time.monotonic() >= status_until:
        status_until = 0.0
        status = "Click to save" if sd_ready else "SD init failed"
        draw_screen()

    time.sleep(0.005)