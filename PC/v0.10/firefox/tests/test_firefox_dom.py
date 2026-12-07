from pathlib import Path
import unittest

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.firefox.options import Options

HELPER = Path(__file__).resolve().parents[1] / 'focus.js'
PAGE = Path('/home/user/Projects/website/Login/login.html')


class FirefoxFocusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        options = Options()
        options.add_argument('-headless')
        options.add_argument('--width=1280')
        options.add_argument('--height=900')
        cls.driver = webdriver.Firefox(options=options)
        cls.driver.set_page_load_timeout(15)
        print('Firefox DOM tests:', cls.driver.capabilities['browserVersion'])

    @classmethod
    def tearDownClass(cls):
        cls.driver.quit()

    def setUp(self):
        self.driver.get(PAGE.as_uri())
        self.driver.execute_script(HELPER.read_text().replace('globalThis.__picoVaultFocus', 'window.__picoVaultFocus'))
        self.driver.execute_script("document.getElementById('email').focus()")

    def request(self, command, lengths=None):
        return self.driver.execute_script('return window.__picoVaultFocus.handle(arguments[0])', {'command': command, 'operation': '11'*16, 'lengths': lengths or {'username': 9, 'password': 12}})

    def test_example_skips_forgot_password_link_and_focuses_real_password(self):
        self.assertTrue(self.request('username'))
        self.driver.find_element(By.ID, 'email').send_keys('test-user')
        self.assertTrue(self.request('password'))
        self.assertEqual(self.driver.execute_script('return document.activeElement.id'), 'password')
        self.driver.find_element(By.ID, 'password').send_keys('DummySecret!', Keys.ENTER)
        self.assertEqual(self.driver.find_element(By.ID, 'email').get_attribute('value'), 'test-user')
        self.assertEqual(self.driver.find_element(By.ID, 'password').get_attribute('value'), 'DummySecret!')

    def test_ambiguous_equal_password_fields_fail(self):
        self.driver.execute_script("const p=document.getElementById('password');const c=p.cloneNode();c.id='other';p.after(c)")
        self.assertFalse(self.request('username'))

    def test_closest_in_same_form_wins_without_reading_values(self):
        self.driver.execute_script("document.getElementById('password').autocomplete='off';const wrap=document.createElement('div');wrap.innerHTML='<input type=password id=other>';document.querySelector('form').append(wrap)")
        self.assertTrue(self.request('username'))
        self.assertTrue(self.request('password'))
        self.assertEqual(self.driver.execute_script('return document.activeElement.id'), 'password')

    def test_hidden_readonly_and_disabled_fields_fail(self):
        for change in ("p.style.display='none'", 'p.disabled=true', 'p.readOnly=true', "p.style.opacity='0'"):
            self.setUp()
            self.driver.execute_script('const p=document.getElementById("password");' + change)
            self.assertFalse(self.request('username'))

    def test_maxlength_is_checked_before_any_typing(self):
        self.driver.execute_script("document.getElementById('password').maxLength=4")
        self.assertFalse(self.request('username'))
        self.assertEqual(self.driver.find_element(By.ID, 'password').get_attribute('value'), '')

    def test_focus_change_or_navigation_blocks_password_phase(self):
        self.assertTrue(self.request('username'))
        self.driver.execute_script("document.querySelector('a').focus()")
        self.assertFalse(self.request('check'))
        self.assertFalse(self.request('password'))
        self.setUp()
        self.assertTrue(self.request('username'))
        self.driver.execute_script("location.hash='changed'")
        self.assertFalse(self.request('password'))

    def test_changed_type_and_detached_password_fail(self):
        self.assertTrue(self.request('username'))
        self.driver.execute_script("document.getElementById('password').type='text'")
        self.assertFalse(self.request('password'))
        self.setUp()
        self.assertTrue(self.request('username'))
        self.driver.execute_script("document.getElementById('password').remove()")
        self.assertFalse(self.request('password'))

    def test_existing_text_is_selected_for_replacement_not_read_by_helper(self):
        self.driver.find_element(By.ID, 'email').send_keys('old-user')
        self.assertTrue(self.request('username'))
        self.driver.find_element(By.ID, 'email').send_keys('test-user')
        self.assertEqual(self.driver.find_element(By.ID, 'email').get_attribute('value'), 'test-user')


if __name__ == '__main__':
    unittest.main(verbosity=2)
