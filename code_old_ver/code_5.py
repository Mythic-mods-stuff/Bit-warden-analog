
import board
import busio
import time
import digitalio
import rotaryio

# ============================================================
# PASSWORD VAULT - PROTOTYPE V1
# Adapted from the user's confirmed working encoder/LCD test.
# Everything remains in code.py for now.
# ============================================================

# -------------------- I2C LCD DRIVER --------------------
# Preserve the exact working I2C order and low-level LCD driver.
i2c = busio.I2C(board.GP1, board.GP0)

LCD_ADDR = 0x27
LCD_RS = 0x01
LCD_EN = 0x04
LCD_BACKLIGHT = 0x08
LCD_COLUMNS = 20
LCD_ROWS = 4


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
    # This is the same line-clearing method used by the working test.
    lcd_set_cursor(0, row)
    lcd_print(" " * LCD_COLUMNS)


def show_screen(lines):
    # IMPORTANT: no extra LCD clear command here.
    # Clear and rewrite each row using the exact technique from the
    # known-working test, to minimize changes to display behavior.
    for row in range(LCD_ROWS):
        text = str(lines[row]) if row < len(lines) else ""
        text = text[:LCD_COLUMNS]

        lcd_clear_line(row)
        lcd_set_cursor(0, row)
        lcd_print(text)


# -------------------- ROTARY ENCODER --------------------
# CLK -> GP2 / physical pin 4
# DT  -> GP3 / physical pin 5
# SW  -> GP4 / physical pin 6
encoder = rotaryio.IncrementalEncoder(board.GP2, board.GP3)

button = digitalio.DigitalInOut(board.GP4)
button.direction = digitalio.Direction.INPUT
button.pull = digitalio.Pull.UP


# -------------------- CONFIGURATION / UI STATE --------------------
VERSION = "Prototype v1"
BUTTON_DEBOUNCE = 0.05
LONG_PRESS_TIME = 0.8
MESSAGE_TIME = 1.5

AUTO_LOCK_OPTIONS = [
    ("30 seconds", 30),
    ("1 minute", 60),
    ("5 minutes", 300),
    ("10 minutes", 600),
    ("Never", None),
]
auto_lock_index = 1  # 1 minute; currently RAM-only.

MAIN_MENU_ITEMS = ["Unlock", "Settings"]
SETTINGS_ITEMS = ["Auto-lock", "About"]

STATE_MAIN_MENU = "main_menu"
STATE_SETTINGS = "settings"
STATE_AUTO_LOCK = "auto_lock"
STATE_ABOUT = "about"
STATE_MESSAGE = "message"

current_state = STATE_MAIN_MENU
menu_index = 0
message_until = 0.0

last_encoder_position = encoder.position
button_was_pressed = False
button_press_time = 0.0
last_button_change = 0.0


# -------------------- SCREEN DRAWING --------------------
def draw_main_menu():
    show_screen([
        "PASSWORD VAULT",
        "",
        ("> " if menu_index == 0 else "  ") + MAIN_MENU_ITEMS[0],
        ("> " if menu_index == 1 else "  ") + MAIN_MENU_ITEMS[1],
    ])


def draw_settings_menu():
    show_screen([
        "SETTINGS",
        "",
        ("> " if menu_index == 0 else "  ") + SETTINGS_ITEMS[0],
        ("> " if menu_index == 1 else "  ") + SETTINGS_ITEMS[1],
    ])


def draw_auto_lock_menu():
    show_screen([
        "AUTO-LOCK",
        "",
        "> " + AUTO_LOCK_OPTIONS[auto_lock_index][0],
        "Click: next option",
    ])


def draw_about_screen():
    show_screen([
        "PASSWORD VAULT",
        VERSION,
        "RP2040",
        "CircuitPython",
    ])


def show_message(line1, line2="", duration=MESSAGE_TIME):
    global current_state, message_until
    show_screen([line1, line2])
    current_state = STATE_MESSAGE
    message_until = time.monotonic() + duration


# -------------------- MENU ACTIONS --------------------
def handle_main_menu_click():
    global current_state, menu_index

    if menu_index == 0:
        # Placeholder only. PIN authentication is not implemented yet.
        show_message("UNLOCK", "PIN NOT ADDED YET")
    else:
        current_state = STATE_SETTINGS
        menu_index = 0
        draw_settings_menu()


def handle_settings_click():
    global current_state, menu_index

    if menu_index == 0:
        current_state = STATE_AUTO_LOCK
        menu_index = auto_lock_index
        draw_auto_lock_menu()
    else:
        current_state = STATE_ABOUT
        draw_about_screen()


def handle_auto_lock_click():
    global auto_lock_index
    auto_lock_index = (auto_lock_index + 1) % len(AUTO_LOCK_OPTIONS)
    draw_auto_lock_menu()


def go_back():
    global current_state, menu_index

    if current_state == STATE_MAIN_MENU:
        return

    if current_state in (STATE_SETTINGS, STATE_MESSAGE):
        current_state = STATE_MAIN_MENU
        menu_index = 0
        draw_main_menu()
    elif current_state == STATE_AUTO_LOCK:
        current_state = STATE_SETTINGS
        menu_index = 0
        draw_settings_menu()
    elif current_state == STATE_ABOUT:
        current_state = STATE_SETTINGS
        menu_index = 1
        draw_settings_menu()


def handle_short_press():
    if current_state == STATE_MAIN_MENU:
        handle_main_menu_click()
    elif current_state == STATE_SETTINGS:
        handle_settings_click()
    elif current_state == STATE_AUTO_LOCK:
        handle_auto_lock_click()
    elif current_state == STATE_MESSAGE:
        go_back()
    # Short press does nothing on About.


# -------------------- INPUT HANDLING --------------------
def handle_encoder_rotation():
    global last_encoder_position, menu_index, auto_lock_index

    position = encoder.position
    movement = position - last_encoder_position
    if movement == 0:
        return

    last_encoder_position = position

    if current_state == STATE_MAIN_MENU:
        menu_index = (menu_index + movement) % len(MAIN_MENU_ITEMS)
        draw_main_menu()
    elif current_state == STATE_SETTINGS:
        menu_index = (menu_index + movement) % len(SETTINGS_ITEMS)
        draw_settings_menu()
    elif current_state == STATE_AUTO_LOCK:
        auto_lock_index = (auto_lock_index + movement) % len(AUTO_LOCK_OPTIONS)
        draw_auto_lock_menu()


def handle_button():
    global button_was_pressed, button_press_time, last_button_change

    now = time.monotonic()
    pressed = not button.value

    if now - last_button_change < BUTTON_DEBOUNCE:
        return

    if pressed and not button_was_pressed:
        button_was_pressed = True
        button_press_time = now
        last_button_change = now
    elif not pressed and button_was_pressed:
        duration = now - button_press_time
        button_was_pressed = False
        last_button_change = now

        if duration >= LONG_PRESS_TIME:
            go_back()
        else:
            handle_short_press()


def handle_message_timeout():
    global current_state, menu_index

    if current_state == STATE_MESSAGE and time.monotonic() >= message_until:
        current_state = STATE_MAIN_MENU
        menu_index = 0
        draw_main_menu()


# -------------------- STARTUP --------------------
def initialize():
    global current_state, menu_index, last_encoder_position

    lcd_init()
    last_encoder_position = encoder.position
    current_state = STATE_MAIN_MENU
    menu_index = 0
    draw_main_menu()


initialize()

while True:
    handle_encoder_rotation()
    handle_button()
    handle_message_timeout()
    time.sleep(0.005)
