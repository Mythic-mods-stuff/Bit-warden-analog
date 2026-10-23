import board
import busio
import time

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


lcd_init()

lcd_set_cursor(0, 0)
lcd_print("Hello, Pico!")

lcd_set_cursor(0, 1)
lcd_print("I2C LCD Works!")

lcd_set_cursor(0, 2)
lcd_print("20x4 LCD")

lcd_set_cursor(0, 3)
lcd_print("All good!")
