from vault_companion.errors import operation_message
from datetime import datetime
import threading
import getpass
from pathlib import Path
from vault_companion.updater import FirmwareUpdate
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
from gi.repository import Gdk, Gio, GLib, Gtk

from vault_companion import __version__
from vault_companion.entry_options import TOKENS, default_sequence, validate_options, step_label
from vault_companion.device import Connection, discover
from vault_companion.preferences import Preferences


class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, application=None, demo=False, preferences=None):
        super().__init__(application=application, title='Pico Vault Companion')
        self.set_default_size(780, 700)
        self.set_size_request(600, 460)
        self.demo = demo
        self.demo_unlocked = False
        self.devices = []
        self.connection = None
        self.generation = 0
        self.closed = False
        self.failed = False
        self.paired = False
        self.advanced = demo
        self.modern = demo
        self.reconnect_serial = None
        self.reconnect_allowed = False
        self.reconnect_armed = False
        self.reconnect_attempts = 0
        self.update_job = None
        self.updating_firmware = False
        self.file_dialog = None
        self.unlocked = False
        self.busy = False
        self.check_required = False
        self.cancel_requested = False
        self.action_feedback = False
        self.current_operation = None
        self.timeout_id = None
        self.credentials = []
        self.edit_selection = None
        self.catalog_feedback = None
        self.edit_choices = []
        self.updating_editor = False
        self.preferences = preferences if preferences is not None else Preferences()
        self.saved_delay = self.preferences.read()
        overlay = Gtk.Overlay()
        self.set_child(overlay)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for side in ('top', 'bottom', 'start', 'end'):
            getattr(root, 'set_margin_' + side)(22)
        overlay.set_child(root)
        header = Gtk.Box(spacing=12)
        self.sidebar_button = Gtk.ToggleButton(label='Connection')
        self.sidebar_button.set_tooltip_text('Show or hide connection and vault status')
        header.append(self.sidebar_button)
        title = Gtk.Label(label='Pico Vault', xalign=0, hexpand=True)
        title.add_css_class('title-1')
        header.append(title)
        version = Gtk.Label(label=__version__)
        version.add_css_class('dim-label')
        header.append(version)
        root.append(header)
        self.sidebar = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_RIGHT, transition_duration=180)
        self.sidebar.set_halign(Gtk.Align.START)
        self.sidebar.set_valign(Gtk.Align.FILL)
        self.sidebar.set_margin_top(66)
        self.sidebar.set_margin_start(12)
        self.sidebar.set_margin_bottom(12)
        frame = Gtk.Frame()
        frame.add_css_class('vault-sidebar')
        self.sidebar_css = Gtk.CssProvider()
        self.sidebar_css.load_from_string('.vault-sidebar { background-color: @theme_bg_color; border: 1px solid alpha(@theme_fg_color, 0.2); border-radius: 10px; }')
        frame.get_style_context().add_provider(self.sidebar_css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        frame.set_size_request(300, -1)
        self.sidebar.set_child(frame)
        sidebar_scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        frame.set_child(sidebar_scroll)
        self.sidebar_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for side in ('top', 'bottom', 'start', 'end'):
            getattr(self.sidebar_content, 'set_margin_' + side)(16)
        sidebar_scroll.set_child(self.sidebar_content)
        overlay.add_overlay(self.sidebar)
        self.sidebar_button.connect('toggled', lambda button: self.sidebar.set_reveal_child(button.get_active()))
        panel_header = Gtk.Box(spacing=8)
        panel_header.append(Gtk.Label(label='Connection', xalign=0, hexpand=True))
        self.sidebar_close = Gtk.Button(icon_name='window-close-symbolic', tooltip_text='Close connection panel')
        self.sidebar_close.connect('clicked', lambda button: self.sidebar_button.set_active(False))
        panel_header.append(self.sidebar_close)
        self.sidebar_content.append(panel_header)
        self.banner = Gtk.Label(label='Demo · locked' if demo else 'Disconnected', xalign=0, wrap=True)
        self.banner.add_css_class('title-3')
        self.sidebar_content.append(self.banner)
        self.model = Gtk.StringList.new([])
        self.selector = Gtk.DropDown(model=self.model)
        self.selector.set_tooltip_text('Available Pico devices; refreshed automatically')
        self.sidebar_content.append(self.selector)
        self.connect_button = Gtk.Button(label='Connect')
        self.connect_button.connect('clicked', self.toggle_connection)
        self.connect_button.add_css_class('suggested-action')
        self.sidebar_content.append(self.connect_button)
        self.message = Gtk.Label(label='Connect, then unlock your Pico.', xalign=0, wrap=True, max_width_chars=30)
        self.message.add_css_class('dim-label')
        self.sidebar_content.append(self.message)
        self.pair_button = Gtk.Button(label='Pair this computer')
        self.pair_button.connect('clicked', self.start_pairing)
        self.sidebar_content.append(self.pair_button)
        self.pair_note = Gtk.Label(label='On the unlocked Pico: Settings → Companion PC → Pair computer. Then pair here, compare codes, turn to Approve and short-click. Reject is selected first; holding rejects.', xalign=0, wrap=True, max_width_chars=30)
        self.sidebar_content.append(self.pair_note)
        self.pair_options = Gtk.Expander(label='Pairing options')
        repair = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        repair.append(Gtk.Label(label='New PC or missing local pairing record? On the Pico choose Forget paired PC, confirm, then open Pair computer and pair here. This preserves vault entries and PIN.', xalign=0, wrap=True, max_width_chars=30))
        self.repair_pair_button = Gtk.Button(label='Pair again')
        self.repair_pair_button.connect('clicked', self.start_pairing)
        repair.append(self.repair_pair_button)
        self.pair_options.set_child(repair)
        self.sidebar_content.append(self.pair_options)
        self.lock_button = Gtk.Button(label='Lock Pico now')
        self.lock_button.connect('clicked', self.lock_pico)
        self.sidebar_content.append(self.lock_button)
        self.reconnect = Gtk.CheckButton(label='Reconnect this Pico automatically', active=True)
        self.sidebar_content.append(self.reconnect)
        self.sidebar_content.append(Gtk.Separator())
        grid = Gtk.Grid(column_spacing=16, row_spacing=12)
        self.fields = {}
        for row, (key, label) in enumerate((('firmware', 'Firmware'), ('vault', 'Vault'), ('mode', 'Mode'), ('checked', 'Last checked'))):
            grid.attach(Gtk.Label(label=label, xalign=0), 0, row, 1, 1)
            value = Gtk.Label(label='Unknown' if key == 'vault' else '—', xalign=0, selectable=True)
            grid.attach(value, 1, row, 1, 1)
            self.fields[key] = value
        self.sidebar_content.append(grid)
        key_controller = Gtk.EventControllerKey()
        key_controller.connect('key-pressed', self.sidebar_key)
        self.add_controller(key_controller)
        self.pages = Gtk.Stack(vexpand=True)
        switcher = Gtk.StackSwitcher(stack=self.pages, halign=Gtk.Align.CENTER)
        root.append(switcher)
        root.append(self.pages)
        def page(name, title):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            box.set_margin_top(12)
            scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            scroll.set_child(box)
            self.pages.add_titled(scroll, name, title)
            return box
        browse = page('credentials', 'Credentials')
        self.browser_toolbar = Gtk.Box(spacing=8)
        self.search = Gtk.SearchEntry(hexpand=True, placeholder_text='Search account or username')
        self.search.connect('search-changed', lambda widget: self.render_catalog(update_editor=False))
        self.browser_toolbar.append(self.search)
        self.catalog_button = Gtk.Button(icon_name='view-refresh-symbolic', tooltip_text='Refresh credentials after changing entries on the Pico')
        self.catalog_button.connect('clicked', self.refresh_catalog)
        self.browser_toolbar.append(self.catalog_button)
        browse.append(self.browser_toolbar)
        self.folder_choices = [None, '']
        self.folder_model = Gtk.StringList.new(['All folders', 'Unfiled'])
        self.folder_filter = Gtk.DropDown(model=self.folder_model)
        self.folder_filter.connect('notify::selected', lambda *args: self.render_catalog(update_editor=False))
        self.favourites_filter = Gtk.CheckButton(label='Favourites only')
        self.favourites_filter.connect('toggled', lambda *args: self.render_catalog(update_editor=False))
        self.filters = Gtk.Box(spacing=8)
        self.filters.append(self.folder_filter)
        self.filters.append(self.favourites_filter)
        browse.append(self.filters)
        self.list_note = Gtk.Label(label='Open Connection, connect your Pico, then unlock it.', xalign=0, wrap=True)
        browse.append(self.list_note)
        self.entry_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.entry_list.connect('row-selected', lambda *args: self.update_controls())
        selection_click = Gtk.GestureClick(button=1)
        selection_click.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        selection_click.connect('pressed', self.toggle_selected_credential)
        self.entry_list.add_controller(selection_click)
        browse.append(self.entry_list)
        self.selection_actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.selection_label = Gtk.Label(label='Choose an entry to type or delete.', xalign=0, wrap=True)
        self.selection_actions.append(self.selection_label)
        self.typing_mode = Gtk.DropDown.new_from_strings(['Username + Enter', 'Password + Enter', 'Username → Tab → password → Enter', 'Saved custom sequence'])
        self.typing_mode.set_selected(1)
        self.typing_mode.connect('notify::selected', lambda *args: self.update_controls())
        self.selection_actions.append(self.typing_mode)
        self.typing_hint = Gtk.Label(xalign=0, wrap=True)
        self.typing_hint.add_css_class('dim-label')
        self.selection_actions.append(self.typing_hint)
        actions = Gtk.Box(spacing=8)
        self.type_button = Gtk.Button(label='Request typing')
        self.type_button.add_css_class('suggested-action')
        self.type_button.connect('clicked', self.type_selected)
        self.delete_button = Gtk.Button(label='Delete entry')
        self.delete_button.add_css_class('destructive-action')
        self.delete_button.connect('clicked', self.delete_selected)
        actions.append(self.type_button)
        actions.append(self.delete_button)
        self.favourite_button = Gtk.Button(label='Toggle favourite')
        self.favourite_button.connect('clicked', self.toggle_favourite)
        actions.append(self.favourite_button)
        self.selection_actions.append(actions)
        browse.append(self.selection_actions)
        editor = page('editor', 'Edit')
        self.mode = Gtk.DropDown.new_from_strings(['Add new entry', 'Edit existing entry'])
        self.mode.connect('notify::selected', self.mode_changed)
        editor.append(self.mode)
        self.edit_picker_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.edit_picker_box.append(Gtk.Label(label='Entry to edit', xalign=0))
        self.edit_model = Gtk.StringList.new(['Choose an entry…'])
        self.edit_selector = Gtk.DropDown(model=self.edit_model, enable_search=True)
        self.edit_selector.connect('notify::selected', self.editor_selection_changed)
        self.edit_picker_box.append(self.edit_selector)
        editor.append(self.edit_picker_box)
        self.editor_hint = Gtk.Label(label='Open Connection and unlock your Pico to edit entries.', xalign=0, wrap=True)
        editor.append(self.editor_hint)
        self.update_note = Gtk.Label(xalign=0, wrap=True)
        editor.append(self.update_note)
        self.change_username = Gtk.CheckButton(label='Change username (empty clears it)')
        self.change_password = Gtk.CheckButton(label='Change password')
        for checkbox in (self.change_username, self.change_password):
            checkbox.connect('toggled', lambda *args: self.update_controls())
            editor.append(checkbox)
        self.entry_fields = {}
        self.field_boxes = {}
        for key, label, maximum in (('site', 'Account / site', 32), ('username', 'Username (optional)', 512), ('password', 'Password', 512)):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            box.append(Gtk.Label(label=label, xalign=0))
            field = Gtk.Entry(max_length=maximum)
            field.connect('changed', lambda *args: self.update_controls())
            if key == 'password':
                field.set_visibility(False)
                field.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            self.entry_fields[key] = field
            self.field_boxes[key] = box
            box.append(field)
            editor.append(box)
        self.change_options = Gtk.CheckButton(label='Change entry options / typing profile')
        self.change_options.connect('toggled', lambda *args: self.update_controls())
        editor.append(self.change_options)
        self.options_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.folder_entry = Gtk.Entry(max_length=20, placeholder_text='Folder (empty = Unfiled)')
        self.favourite_entry = Gtk.CheckButton(label='Favourite')
        self.sequence_entry = Gtk.Entry(max_length=180, placeholder_text='username, tab, password, enter')
        self.sequence_entry.set_text('username, tab, password, enter')
        self.options_box.append(Gtk.Label(label='Saved custom sequence: exact steps; no automatic Enter', xalign=0, wrap=True))
        self.options_box.append(self.folder_entry)
        self.options_box.append(self.favourite_entry)
        self.options_box.append(self.sequence_entry)
        sequence_buttons = Gtk.Box(spacing=8)
        self.sequence_step = Gtk.DropDown.new_from_strings(['Username', 'Password', 'Tab', 'Enter', 'Shift+Tab', 'Wait'])
        append_step = Gtk.Button(label='Add step')
        append_step.connect('clicked', self.append_sequence_step)
        remove_step = Gtk.Button(label='Remove last')
        remove_step.connect('clicked', self.remove_sequence_step)
        for widget in (self.sequence_step, append_step, remove_step):
            sequence_buttons.append(widget)
        self.options_box.append(sequence_buttons)
        self.wait_seconds = Gtk.SpinButton.new_with_range(1, 30, 1)
        self.wait_seconds.set_value(1)
        self.options_box.append(Gtk.Label(label='Wait step seconds (total at most 60)', xalign=0))
        self.options_box.append(self.wait_seconds)
        self.profile_layout = Gtk.DropDown.new_from_strings(['Default layout', 'US', 'German ISO'])
        self.override_delay = Gtk.CheckButton(label='Override starting delay for this entry')
        self.profile_delay = Gtk.SpinButton.new_with_range(0, 30, 1)
        for widget in (self.profile_layout, self.override_delay, self.profile_delay):
            self.options_box.append(widget)
        editor.append(self.options_box)
        self.profile_layout.connect('notify::selected', lambda *args: self.update_controls())
        self.override_delay.connect('toggled', lambda *args: self.update_controls())
        self.profile_delay.connect('value-changed', lambda *args: self.update_controls())
        self.folder_entry.connect('changed', lambda *args: self.update_controls())
        self.sequence_entry.connect('changed', lambda *args: self.update_controls())
        self.favourite_entry.connect('toggled', lambda *args: self.update_controls())
        self.reveal = Gtk.CheckButton(label='Show password')
        self.reveal.connect('toggled', lambda widget: self.entry_fields['password'].set_visibility(widget.get_active()))
        editor.append(self.reveal)
        self.generator_expander = Gtk.Expander(label='Generate a password')
        generator = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        generator_options = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE)
        self.generator_groups = {}
        for name, label in (('lower', 'abc'), ('upper', 'ABC'), ('digits', '123'), ('symbols', 'Symbols + space'), ('german', 'German (DE only)')):
            option = Gtk.CheckButton(label=label, active=True)
            self.generator_groups[name] = option
            generator_options.insert(option, -1)
        generator.append(generator_options)
        controls = Gtk.Box(spacing=8)
        controls.append(Gtk.Label(label='Length'))
        self.generator_length = Gtk.SpinButton.new_with_range(1, 512, 1)
        self.generator_length.set_value(16)
        controls.append(self.generator_length)
        self.generate_button = Gtk.Button(label='Generate')
        self.generate_button.connect('clicked', self.generate_password)
        controls.append(self.generate_button)
        generator.append(controls)
        self.generator_note = Gtk.Label(label='Uses the Pico layout. Maximum 512 characters; generation never submits.', xalign=0, wrap=True)
        generator.append(self.generator_note)
        self.generator_expander.set_child(generator)
        editor.append(self.generator_expander)
        self.save_button = Gtk.Button(label='Request approval on Pico')
        self.save_button.add_css_class('suggested-action')
        self.save_button.connect('clicked', self.send_entry)
        editor.append(self.save_button)
        settings = page('settings', 'Settings')
        settings.append(Gtk.Label(label='Typing delay', xalign=0))
        self.typing_delay = Gtk.SpinButton.new_with_range(0, 30, 1)
        self.typing_delay.set_value(self.saved_delay)
        self.typing_delay.connect('value-changed', lambda *args: self.update_controls())
        settings.append(self.typing_delay)
        settings.append(Gtk.Label(label='Seconds to focus the login field after Pico approval. Zero starts immediately. Every typing mode ends with Enter.', xalign=0, wrap=True))
        self.save_preferences_button = Gtk.Button(label='Remember this delay')
        self.save_preferences_button.connect('clicked', self.save_preferences)
        settings.append(self.save_preferences_button)
        settings.append(Gtk.Separator())
        settings.append(Gtk.Label(label='Firefox field assistance is optional: enable Firefox focus in the Pico settings, install the helper from this release, and focus the username input during the countdown. If Firefox cannot confirm a suitable password field, typing stops. With the option off, combined typing remains username → Tab → password → Enter.', xalign=0, wrap=True))
        self.backup_button = Gtk.Button(label='Back up encrypted vault…')
        self.backup_button.connect('clicked', lambda button: self.choose_backup(False))
        self.restore_button = Gtk.Button(label='Restore encrypted backup…')
        self.restore_button.connect('clicked', lambda button: self.choose_backup(True))
        settings.append(self.backup_button)
        settings.append(self.restore_button)
        settings.append(Gtk.Label(label='Restore replaces all entries/settings. Approve and enter the backup PIN on the Pico. Backups remain encrypted and keep their original PIN.', xalign=0, wrap=True))
        self.firmware_button = Gtk.Button(label='Choose firmware ZIP and check update…')
        self.firmware_button.connect('clicked', self.choose_firmware)
        self.update_target = Gtk.Entry(text='/run/media/' + getpass.getuser() + '/CIRCUITPY', placeholder_text='Maintenance CIRCUITPY mount point')
        self.update_target.connect('changed', self.update_target_changed)
        self.update_status = Gtk.Label(label='Close the connection, hold the Pico button while plugging in USB, then choose an official firmware ZIP. A dry run comes before installation.', xalign=0, wrap=True)
        self.install_button = Gtk.Button(label='Install the checked firmware')
        self.install_button.set_sensitive(False)
        self.install_button.connect('clicked', self.install_firmware)
        for widget in (self.firmware_button, self.update_target, self.update_status, self.install_button):
            settings.append(widget)
        settings.append(Gtk.Label(label='Passwords are never downloaded into the app. Typing sends the chosen field to the focused application. Every change, deletion and typing request needs approval on the Pico. Use a trusted direct USB connection.', xalign=0, wrap=True))
        self.action_footer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.operation_message = Gtk.Label(label='', xalign=0, wrap=True)
        self.action_footer.append(self.operation_message)
        self.cancel_button = Gtk.Button(label='Cancel pending action')
        self.cancel_button.connect('clicked', self.cancel_operation)
        self.action_footer.append(self.cancel_button)
        self.check_notice = Gtk.Label(label='Previous action unconfirmed. Check the Pico and focused application before retrying.', xalign=0, wrap=True)
        self.check_notice.add_css_class('warning')
        self.action_footer.append(self.check_notice)
        self.ack_button = Gtk.Button(label='I checked the result')
        self.ack_button.connect('clicked', self.acknowledge_outcome)
        self.action_footer.append(self.ack_button)
        root.append(self.action_footer)
        self.connect('close-request', self.on_close)
        if demo:
            self.selector.set_sensitive(False)
            self.connect_button.set_label('Demo: toggle lock')
            self.fields['firmware'].set_text('2.5 (simulated)')
            self.fields['mode'].set_text('Demo')
            self.fields['vault'].set_text('Locked')
            self.message.set_text('Demo only. No serial port opens.')
        else:
            self.refresh()
            self.timeout_id = GLib.timeout_add_seconds(3, self.refresh_tick)
        self.mode.set_selected(1)
        self.update_controls()

    def sidebar_key(self, controller, keyval, keycode, state):
        if keyval == Gdk.KEY_Escape and self.sidebar.get_reveal_child():
            self.sidebar_button.set_active(False)
            return True
        return False

    def toggle_selected_credential(self, gesture, presses, x, y):
        row = self.entry_list.get_row_at_y(int(y))
        if not self.busy and row is not None and row == self.entry_list.get_selected_row():
            self.entry_list.unselect_row(row)
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)

    def selected_entry(self):
        row = self.entry_list.get_selected_row()
        return getattr(row, 'metadata', None) if row is not None else None

    def append_sequence_step(self, button=None):
        current = self.sequence_entry.get_text().strip()
        selected = self.sequence_step.get_selected()
        token = TOKENS[selected] if selected < len(TOKENS) else 'wait:' + str(self.wait_seconds.get_value_as_int())
        self.sequence_entry.set_text((current + ', ' if current else '') + token)

    def remove_sequence_step(self, button=None):
        self.sequence_entry.set_text(', '.join(self.sequence_entry.get_text().split(',')[:-1]).strip())

    def entry_options(self):
        value = {'folder': self.folder_entry.get_text(), 'favourite': self.favourite_entry.get_active(),
                 'sequence': [({'wait': int(step.strip().lower().split(':', 1)[1])} if step.strip().lower().startswith('wait:') else step.strip().lower()) for step in self.sequence_entry.get_text().split(',')]}
        if self.modern and (self.profile_layout.get_selected() != 0 or self.override_delay.get_active() or (self.edit_selection is not None and ('typing_layout' in self.edit_selection or 'typing_delay' in self.edit_selection))):
            value.update(typing_layout=('default', 'US', 'DE')[self.profile_layout.get_selected()], typing_delay=self.profile_delay.get_value_as_int() if self.override_delay.get_active() else None)
        elif any(isinstance(step, dict) or step == 'shift_tab' for step in value['sequence']):
            raise ValueError('Requires firmware v2.9')
        validate_options(value)
        return value

    def lock_pico(self, button=None):
        if self.connection is None or not self.paired or not self.advanced:
            return
        if self.connection.submit('lock'):
            self.clear_catalog()
            self.clear_private_fields()
            self.unlocked = False
            self.action_feedback = True
            self.operation_message.set_text('Lock requested. Waiting for the Pico to confirm.')
            self.update_controls()

    def toggle_favourite(self, button=None):
        entry = self.selected_entry()
        if entry is not None and self.advanced:
            self.manage_entry('manage_update', {'changes': {'favourite': not entry.get('favourite', False)}})

    def clear_private_fields(self):
        for field in self.entry_fields.values():
            field.set_text('')
        self.search.set_text('')
        self.folder_entry.set_text('')
        self.favourite_entry.set_active(False)
        self.sequence_entry.set_text('username, tab, password, enter')
        self.profile_layout.set_selected(0)
        self.override_delay.set_active(False)
        self.profile_delay.set_value(0)
        self.change_options.set_active(False)
        self.reveal.set_active(False)

    def clear_catalog(self):
        self.credentials = []
        self.edit_selection = None
        self.folder_choices = [None, '']
        self.folder_model.splice(0, self.folder_model.get_n_items(), ['All folders', 'Unfiled'])
        self.folder_filter.set_selected(0)
        self.render_catalog()
        if self.mode.get_selected() == 1:
            self.entry_fields['username'].set_text('')
            self.entry_fields['password'].set_text('')

    def render_catalog(self, update_editor=True):
        if not hasattr(self, 'entry_list'):
            return
        while self.entry_list.get_first_child() is not None:
            self.entry_list.remove(self.entry_list.get_first_child())
        query = self.search.get_text().casefold()
        for entry in sorted(self.credentials, key=lambda item: (not item.get('favourite', False), item['site'].casefold(), item['username'].casefold())):
            selected_folder = self.folder_filter.get_selected()
            folder = self.folder_choices[selected_folder] if selected_folder < len(self.folder_choices) else None
            if folder is not None and entry.get('folder', '') != folder or self.favourites_filter.get_active() and not entry.get('favourite', False):
                continue
            if query and query not in (entry['site'] + ' ' + entry['username'] + ' ' + entry.get('folder', '')).casefold():
                continue
            row = Gtk.ListBoxRow()
            row.metadata = entry
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            for side in ('top', 'bottom', 'start', 'end'):
                getattr(content, 'set_margin_' + side)(10)
            title = Gtk.Label(label=('★ ' if entry.get('favourite', False) else '') + entry['site'] + (' · ' + entry['folder'] if entry.get('folder') else ''), xalign=0, wrap=True)
            title.add_css_class('heading')
            content.append(title)
            username = Gtk.Label(label=entry['username'] or '(no username)', xalign=0, wrap=True)
            username.add_css_class('dim-label')
            content.append(username)
            row.set_child(content)
            self.entry_list.append(row)
        if update_editor:
            previous = self.edit_selection
            self.updating_editor = True
            self.edit_choices = sorted(self.credentials, key=lambda item: (not item.get('favourite', False), item['site'].casefold(), item['username'].casefold()))
            labels = ['Choose an entry…'] + [entry['site'] + ' · ' + (entry['username'] or '(no username)') for entry in self.edit_choices]
            self.edit_model.splice(0, self.edit_model.get_n_items(), labels)
            selected = next((i + 1 for i, entry in enumerate(self.edit_choices) if previous is not None and (entry['catalog'], entry['target']) == (previous['catalog'], previous['target'])), 0)
            self.edit_selector.set_selected(selected)
            self.updating_editor = False
            self.editor_selection_changed()
        self.update_controls()

    def refresh_catalog(self, button=None):
        if self.demo:
            return
        if self.connection is not None and self.unlocked and self.paired and not self.busy:
            if self.connection.submit('catalog'):
                self.catalog_feedback = (self.operation_message.get_text(), self.action_feedback)
                self.operation_message.set_text('Refreshing entries…')
                self.current_operation = 'catalog'
                self.cancel_requested = False
                self.busy = True
                self.update_controls()

    def editor_selection_changed(self, *args, force=False):
        if self.updating_editor or not hasattr(self, 'ack_button'):
            return
        index = self.edit_selector.get_selected()
        selected = self.edit_choices[index - 1] if 1 <= index <= len(self.edit_choices) else None
        if self.mode.get_selected() != 1:
            self.edit_selection = None
            self.update_controls()
            return
        same = selected is not None and self.edit_selection is not None and (selected['catalog'], selected['target']) == (self.edit_selection['catalog'], self.edit_selection['target'])
        if force or not same:
            self.edit_selection = dict(selected) if selected else None
            self.change_username.set_active(False)
            self.change_password.set_active(False)
            self.entry_fields['username'].set_text(selected['username'] if selected else '')
            self.entry_fields['password'].set_text('')
            self.reveal.set_active(False)
            self.change_options.set_active(False)
            self.profile_layout.set_selected(('default', 'US', 'DE').index(selected.get('typing_layout', 'default')) if selected else 0)
            self.override_delay.set_active(selected is not None and selected.get('typing_delay') is not None)
            self.profile_delay.set_value((selected.get('typing_delay') or 0) if selected else 0)
            self.folder_entry.set_text(selected.get('folder', '') if selected else '')
            self.favourite_entry.set_active(selected.get('favourite', False) if selected else False)
            self.sequence_entry.set_text(', '.join(step_label(step) for step in selected.get('sequence', default_sequence(selected))) if selected else 'username, tab, password, enter')
        self.update_controls()

    def mode_changed(self, *args):
        if not hasattr(self, 'ack_button'):
            return
        if self.mode.get_selected() == 1:
            self.editor_selection_changed(force=True)
        else:
            self.edit_selection = None
            for field in self.entry_fields.values():
                field.set_text('')
            self.folder_entry.set_text('')
            self.profile_layout.set_selected(0)
            self.override_delay.set_active(False)
            self.profile_delay.set_value(0)
            self.favourite_entry.set_active(False)
            self.sequence_entry.set_text('username, tab, password, enter')
            self.change_options.set_active(False)
            self.reveal.set_active(False)
        self.update_controls()

    def start_add(self, button=None):
        if self.busy:
            return
        self.mode.set_selected(0)
        self.mode_changed()
        self.pages.set_visible_child_name('editor')

    def start_edit(self, button=None):
        if self.busy:
            return
        self.mode.set_selected(1)
        self.pages.set_visible_child_name('editor')
        self.update_controls()

    def manage_entry(self, kind, extra=None):
        entry = self.selected_entry()
        if entry is None or self.connection is None or not self.unlocked or not self.paired or self.busy or self.check_required:
            return
        request = {'catalog': entry['catalog'], 'target': entry['target']}
        request.update(extra or {})
        if self.connection.submit(kind, request):
            self.cancel_requested = False
            self.busy = True
            self.current_operation = kind
            self.operation_message.set_text('Review ' + entry['site'] + ' on the Pico. Use Info to check its username, then approve or reject.')
            self.update_controls()

    def delete_selected(self, button=None):
        self.manage_entry('delete')

    def type_selected(self, button=None):
        self.manage_entry('type', {'mode': ('username', 'password', 'both', 'custom')[self.typing_mode.get_selected()], 'delay': self.typing_delay.get_value_as_int()})

    def save_preferences(self, button=None):
        try:
            self.preferences.save(self.typing_delay.get_value_as_int())
            self.operation_message.set_text('Typing delay remembered.')
            self.saved_delay = self.typing_delay.get_value_as_int()
        except Exception:
            self.operation_message.set_text('Could not save the typing delay.')
        self.action_feedback = True
        self.update_controls()

    def update_controls(self):
        if not hasattr(self, 'ack_button') or self.updating_editor:
            return
        ready = self.connection is not None and self.unlocked and not self.demo
        self.backup_button.set_sensitive(self.modern and self.connection is not None and self.paired and self.unlocked and not self.busy and not self.demo)
        self.restore_button.set_sensitive(self.modern and self.connection is not None and self.paired and not self.busy and not self.check_required and not self.demo)
        self.firmware_button.set_sensitive(not self.busy and not self.updating_firmware and not self.demo)
        for widget in (self.profile_layout, self.override_delay, self.profile_delay, self.wait_seconds):
            widget.set_sensitive(self.modern and not self.busy)
        self.lock_button.set_visible(self.connection is not None and self.paired and self.advanced and not self.demo)
        self.lock_button.set_sensitive(self.connection is not None and self.paired and self.advanced)
        self.filters.set_visible(self.advanced and self.unlocked)
        self.favourite_button.set_visible(self.advanced)
        usable = self.unlocked and (self.demo or (ready and self.paired))
        updating = self.mode.get_selected() == 1
        selected = self.selected_entry()
        allowed = ready and self.paired and not self.busy and not self.check_required and selected is not None
        self.selection_actions.set_visible(usable and selected is not None and not self.busy and not self.check_required)
        self.delete_button.set_sensitive(allowed)
        self.type_button.set_sensitive(allowed and (self.typing_mode.get_selected() != 3 or self.advanced))
        self.favourite_button.set_sensitive(allowed and self.advanced)
        self.typing_mode.set_sensitive(not self.busy)
        self.typing_delay.set_sensitive(not self.busy)
        effective_delay = selected.get('typing_delay') if selected is not None else None
        effective_delay = self.typing_delay.get_value_as_int() if effective_delay is None else effective_delay
        hint = str(effective_delay) + ' seconds after Pico approval to focus the login field.'
        if selected is not None and selected.get('typing_layout', 'default') != 'default':
            hint += ' Entry layout: ' + selected['typing_layout'] + '.'
        if self.typing_mode.get_selected() == 3 and selected is not None:
            hint += ' Steps: ' + ' → '.join(step_label(step).title() for step in selected.get('sequence', default_sequence(selected))) + '. No implicit Enter. Requires Firefox focus Off.'
        self.typing_hint.set_text(hint)
        self.catalog_button.set_visible(usable and not self.demo and not self.busy)
        self.catalog_button.set_sensitive(ready and self.paired and not self.busy)
        self.search.set_visible(usable and bool(self.credentials))
        self.entry_list.set_visible(usable and bool(self.credentials))
        self.entry_list.set_sensitive(not self.busy)
        self.selection_label.set_text((selected['site'] + ' · ' + (selected['username'] or '(no username)')) if selected else '')
        self.mode.set_visible(usable)
        self.mode.set_sensitive(not self.busy)
        self.edit_picker_box.set_visible(usable and updating and bool(self.credentials))
        self.edit_selector.set_sensitive(not self.busy)
        editing = usable and updating and self.edit_selection is not None
        form = usable and (not updating or editing)
        self.update_note.set_visible(editing)
        if editing:
            self.update_note.set_text(self.edit_selection['site'] + ' · ' + (self.edit_selection['username'] or '(no username)'))
        self.editor_hint.set_visible(not form)
        if not usable:
            self.editor_hint.set_text('Open Connection and toggle the demo lock to preview editing.' if self.demo else 'Open Connection, connect and unlock your Pico. Pair there if needed.')
        elif updating and not self.credentials:
            self.editor_hint.set_text('No entries to edit. Choose Add new entry above.')
        elif updating:
            self.editor_hint.set_text('Choose the entry to change above, then select the fields to update.')
        for checkbox in (self.change_username, self.change_password):
            checkbox.set_visible(editing)
            checkbox.set_sensitive(not self.busy)
        for key, field in self.entry_fields.items():
            chosen = not updating or (key == 'username' and self.change_username.get_active()) or (key == 'password' and self.change_password.get_active())
            self.field_boxes[key].set_visible(form and chosen)
            field.set_sensitive(not self.busy and chosen)
        self.change_options.set_visible(editing and self.advanced)
        self.options_box.set_visible(form and self.advanced and (not updating or self.change_options.get_active()))
        self.options_box.set_sensitive(not self.busy)
        password = self.entry_fields['password'].get_text()
        password_shown = form and (not updating or self.change_password.get_active())
        self.reveal.set_visible(password_shown and bool(password))
        if (not password or not password_shown) and self.reveal.get_active():
            self.reveal.set_active(False)
        self.generator_expander.set_visible(form)
        self.generate_button.set_sensitive(form and not self.busy and (self.demo or ready))
        self.generator_length.set_sensitive(not self.busy)
        for option in self.generator_groups.values():
            option.set_sensitive(not self.busy)
        if updating:
            username_changed = self.change_username.get_active() and self.edit_selection is not None and self.entry_fields['username'].get_text() != self.edit_selection['username']
            password_changed = self.change_password.get_active() and bool(password)
            options_changed = self.advanced and self.change_options.get_active()
            complete = (username_changed or password_changed or options_changed) and (not self.change_password.get_active() or bool(password))
        else:
            complete = bool(self.entry_fields['site'].get_text().strip()) and bool(password)
        if form and not complete and not self.busy:
            self.editor_hint.set_visible(True)
            if not updating:
                self.editor_hint.set_text('Enter an account name and password. The username is optional.')
            elif self.change_password.get_active() and not password:
                self.editor_hint.set_text('Enter a replacement password, or uncheck Change password.')
            elif not self.change_username.get_active() and not self.change_password.get_active() and not (self.advanced and self.change_options.get_active()):
                self.editor_hint.set_text('Choose which fields to change.')
            else:
                self.editor_hint.set_text('Enter a different username or choose Change password.')
        self.save_button.set_label('Request update' if updating else 'Request new entry')
        self.save_button.set_visible(form and complete and not self.busy and not self.check_required)
        self.save_button.set_sensitive(ready and self.paired and complete and not self.busy and not self.check_required and (not updating or self.edit_selection is not None))
        self.pair_button.set_visible(ready and not self.paired and not self.busy)
        self.pair_button.set_sensitive(ready and not self.busy)
        self.pair_note.set_visible(self.connection is not None and not self.paired and not self.demo)
        self.pair_options.set_visible(ready and self.paired and not self.busy)
        self.repair_pair_button.set_sensitive(ready and not self.busy)
        self.selector.set_visible(not self.demo and self.connection is None and bool(self.devices))
        self.connect_button.set_visible(self.demo or self.connection is not None or bool(self.devices))
        self.connect_button.set_sensitive(not self.updating_firmware and (self.demo or self.connection is not None or bool(self.devices)))
        cancellable = self.busy and self.connection is not None and self.current_operation in ('pair', 'save', 'update', 'manage_update', 'delete', 'type', 'catalog', 'backup', 'restore')
        self.cancel_button.set_visible(cancellable)
        self.cancel_button.set_sensitive(cancellable and not self.cancel_requested)
        self.cancel_button.set_label('Cancel requested…' if self.cancel_requested else 'Cancel refresh' if self.current_operation == 'catalog' else 'Cancel pending action')
        self.check_notice.set_visible(self.check_required)
        self.ack_button.set_visible(self.check_required)
        self.ack_button.set_sensitive(ready and not self.busy)
        self.save_preferences_button.set_visible(self.typing_delay.get_value_as_int() != self.saved_delay and not self.busy)
        self.operation_message.set_visible(self.busy or self.action_feedback)
        self.action_footer.set_visible(self.busy or self.action_feedback or self.check_required)
        footer_space = max(self.action_footer.get_height(), 180 if self.check_required else 108) + 22 if self.action_footer.get_visible() else 12
        self.sidebar.set_margin_bottom(footer_space)
        if not self.busy:
            self.cancel_requested = False
        if not usable:
            self.list_note.set_text('Open Connection and toggle the demo lock to preview entries.' if self.demo else 'Open Connection, connect your Pico, then unlock and pair it.')
        elif self.busy and self.current_operation == 'catalog':
            self.list_note.set_text('Loading entries…')
        elif not self.credentials:
            self.list_note.set_text('No entries yet. Open Edit and choose Add new entry.')
        else:
            self.list_note.set_text('Choose an entry to type or delete. To change an entry, use Edit.')

    def generate_password(self, button=None):
        if self.busy:
            return
        options = {'length': self.generator_length.get_value_as_int(),
                   'groups': [name for name, option in self.generator_groups.items() if option.get_active()]}
        if self.demo:
            from vault_companion.generator import generate
            try:
                self.receive(self.generation, {'kind': 'generated', 'value': generate(options['length'], options['groups'], 'US'), 'layout': 'US (demo)'})
            except (ValueError, RuntimeError) as exc:
                self.generator_note.set_text(str(exc))
        elif self.connection is not None and self.paired and self.unlocked:
            if self.connection.submit('generate', options):
                self.current_operation = 'generate'
                self.cancel_requested = False
                self.busy = True
                self.operation_message.set_text('Checking the Pico keyboard layout…')
                self.update_controls()

    def acknowledge_outcome(self, button=None):
        if self.connection is not None and self.check_required and not self.busy:
            if self.connection.submit('ack'):
                self.current_operation = 'ack'
                self.cancel_requested = False
                self.busy = True
                self.update_controls()

    def start_pairing(self, button=None):
        if self.connection is None or self.busy:
            return
        if self.connection.submit('pair'):
            self.current_operation = 'pair'
            self.cancel_requested = False
            self.busy = True
            self.operation_message.set_text('Waiting for the Pico pairing window. Compare codes, turn to Approve, then short-click. Holding rejects.')
            self.update_controls()

    def show_feedback(self, message):
        self.action_feedback = True
        self.operation_message.set_text(message)
        self.update_controls()

    def send_entry(self, button=None):
        if self.connection is None or self.busy or not self.paired or not self.unlocked or self.check_required:
            return
        updating = self.mode.get_selected() == 1
        if updating:
            if self.edit_selection is None:
                self.show_feedback('Choose the entry to edit in the Edit tab.')
                return
            entry = {}
            if self.change_username.get_active():
                entry['username'] = self.entry_fields['username'].get_text()
            if self.change_password.get_active():
                entry['password'] = self.entry_fields['password'].get_text()
            if self.advanced and self.change_options.get_active():
                try:
                    entry.update(self.entry_options())
                except ValueError:
                    self.show_feedback('Use a folder of up to 20 ASCII characters and 1–12 sequence steps including Username or Password.')
                    return
            if not entry:
                self.show_feedback('Select the fields or entry options to change.')
                return
            if 'password' in entry and not entry['password']:
                self.show_feedback('A replacement password cannot be empty.')
                return
        else:
            entry = {key: field.get_text() for key, field in self.entry_fields.items()}
            if not entry['site'].strip() or not entry['password']:
                self.show_feedback('Enter an account name and password. Username may be empty.')
                return
        if not updating and self.advanced:
            try:
                entry.update(self.entry_options())
                if not entry['username'] and entry['sequence'] == ['username', 'tab', 'password', 'enter']:
                    entry['sequence'] = ['password', 'enter']
            except ValueError:
                self.show_feedback('Use a folder of up to 20 ASCII characters and 1–12 sequence steps including Username or Password.')
                return
        if any(ord(c) < 32 or ord(c) == 127 for value in entry.values() if isinstance(value, str) for c in value):
            self.show_feedback('Control characters are not supported.')
            return
        kind = 'manage_update' if updating else 'save'
        if updating:
            entry = {'catalog': self.edit_selection['catalog'], 'target': self.edit_selection['target'], 'changes': entry}
        if self.connection.submit(kind, entry):
            self.current_operation = kind
            self.cancel_requested = False
            self.busy = True
            self.operation_message.set_text('Waiting for approval. Check the account and changed fields on the Pico.')
            self.reveal.set_active(False)
            self.update_controls()

    def cancel_operation(self, button=None):
        if self.connection is not None and self.busy and not self.cancel_requested:
            self.cancel_requested = True
            self.connection.cancel()
            self.operation_message.set_text('Cancellation requested. An already approved action may have completed.')
            self.update_controls()

    def refresh(self):
        if self.connection is not None or self.closed:
            return
        selected = self.selector.get_selected()
        current = self.devices[selected].path if selected < len(self.devices) else None
        try:
            self.devices = discover()
        except Exception:
            self.devices = []
            self.message.set_text('Unable to list USB devices. Check your USB connection.')
        self.model.splice(0, self.model.get_n_items(), [device.label for device in self.devices])
        if self.devices:
            match = next((i for i, device in enumerate(self.devices) if device.path == current), 0)
            self.selector.set_selected(match)
        self.connect_button.set_sensitive(bool(self.devices))
        if not self.devices:
            self.message.set_text('No Pico found. Connect it in normal mode; the device list refreshes automatically.')
        self.update_controls()

    def refresh_tick(self):
        if self.closed:
            return GLib.SOURCE_REMOVE
        self.refresh()
        if self.reconnect_armed and self.reconnect.get_active() and self.reconnect_attempts < 5 and self.connection is None:
            matches = [i for i, device in enumerate(self.devices) if device.serial_number and device.serial_number == self.reconnect_serial]
            if len(matches) == 1:
                self.selector.set_selected(matches[0])
                self.reconnect_attempts += 1
                self.toggle_connection(automatic=True)
        return GLib.SOURCE_CONTINUE

    def toggle_connection(self, button=None, automatic=False):
        if self.demo:
            self.demo_unlocked = not self.demo_unlocked
            self.receive(self.generation, {'kind': 'status', 'vault': 'unlocked' if self.demo_unlocked else 'locked'})
            if self.demo_unlocked:
                self.receive(self.generation, {'kind': 'catalog', 'entries': [{'catalog': 'aa'*16, 'target': '11'*16, 'site': 'Example mail', 'username': 'demo@example.test'}, {'catalog': 'aa'*16, 'target': '22'*16, 'site': 'Workshop', 'username': 'demo-user'}]})
            self.fields['checked'].set_text(datetime.now().strftime('%H:%M:%S'))
            return
        if self.connection is not None:
            self.disconnect()
            return
        selected = self.selector.get_selected()
        if selected >= len(self.devices):
            return
        if not automatic:
            self.reconnect_attempts = 0
        self.reconnect_serial = self.devices[selected].serial_number or None
        self.reconnect_armed = False
        self.failed = False
        self.generation += 1
        generation = self.generation
        self.connection = Connection(self.devices[selected], lambda event: GLib.idle_add(self.receive, generation, event))
        self.banner.set_text('Connecting…')
        self.message.set_text('Checking the Pico status interface…')
        self.fields['vault'].set_text('Unknown')
        self.connect_button.set_label('Disconnect')
        self.selector.set_sensitive(False)
        self.connection.start()
        self.update_controls()

    def receive(self, generation, event):
        if self.closed or generation != self.generation:
            return GLib.SOURCE_REMOVE
        kind = event['kind']
        if kind in ('operation', 'pair_code', 'generated', 'result', 'acknowledged', 'operation_error', 'catalog_error'):
            self.action_feedback = True
        if kind == 'transfer_done':
            if event['state'] == 'uncertain':
                self.check_required = True
            self.busy = False
            self.cancel_requested = False
            self.clear_private_fields()
            message = ('Encrypted backup saved and verified.' if event['operation'] == 'backup' else 'Vault restored. Unlock with the backup PIN on the Pico.') if event['state'] == 'saved' else 'Backup/restore ' + event['state'] + '. Check the Pico before retrying.'
            self.show_feedback(message)
            self.update_controls()
            return GLib.SOURCE_REMOVE
        if kind == 'connected':
            self.modern = 'backup-restore' in event.get('capabilities', [])
            self.reconnect_allowed = True
            self.reconnect_attempts = 0
            self.banner.set_text('Connected')
            self.message.set_text('Unlock on your Pico. Status updates automatically.')
            self.fields['firmware'].set_text(event['firmware'])
            self.fields['mode'].set_text('Normal')
            self.paired = event.get('paired', False)
            self.advanced = 'entry-options' in event.get('capabilities', [])
            self.check_required = self.check_required or event.get('check_required', False)
            self.operation_message.set_text('Paired computer. Return the Pico to its main menu to save.' if self.paired else 'Unlock the Pico; open Settings → Companion PC → Pair computer, then click Pair here.')
        elif kind == 'status':
            self.banner.set_text('Connected')
            self.unlocked = event['vault'] == 'unlocked'
            if not self.unlocked:
                self.catalog_feedback = None
                self.clear_catalog()
                self.clear_private_fields()
                self.operation_message.set_text('Vault locked. Unlock on the Pico to browse.')
                self.action_feedback = False
            self.fields['vault'].set_text('Unlocked' if self.unlocked else 'Locked')
            self.fields['checked'].set_text(datetime.now().strftime('%H:%M:%S'))
            self.message.set_text('Unlock on your Pico. Status updates automatically.')
        elif kind == 'catalog_loading':
            if self.catalog_feedback is None:
                self.catalog_feedback = (self.operation_message.get_text(), self.action_feedback)
            self.cancel_requested = False
            self.busy = True
            self.current_operation = 'catalog'
            self.operation_message.set_text('Loading entries…')
        elif kind == 'catalog_clear':
            self.clear_catalog()
        elif kind == 'catalog':
            self.busy = False
            if self.catalog_feedback is not None:
                text, self.action_feedback = self.catalog_feedback
                self.operation_message.set_text(text)
                self.catalog_feedback = None
            if self.unlocked:
                self.credentials = list(event['entries'])
                folders = sorted(set(entry.get('folder', '') for entry in self.credentials if entry.get('folder', '')))
                old_index = self.folder_filter.get_selected()
                old_folder = self.folder_choices[old_index] if old_index < len(self.folder_choices) else None
                self.folder_choices = [None, ''] + folders
                self.folder_model.splice(0, self.folder_model.get_n_items(), ['All folders', 'Unfiled'] + folders)
                self.folder_filter.set_selected(self.folder_choices.index(old_folder) if old_folder in self.folder_choices else 0)
                self.render_catalog()
                self.list_note.set_text(str(len(self.credentials)) + ' entries · account names and usernames only')
        elif kind == 'catalog_error':
            self.catalog_feedback = None
            self.operation_message.set_text(event['message'])
            self.busy = False
            self.clear_catalog()
            self.list_note.set_text(event['message'])
        elif kind == 'locked':
            self.unlocked = False
            self.busy = False
            self.clear_catalog()
            self.clear_private_fields()
            self.fields['vault'].set_text('Locked')
            self.operation_message.set_text('Pico locked. Unlock on the device to continue.')
            self.action_feedback = True
        elif kind == 'pair_code':
            self.operation_message.set_text('Compare code ' + event['code'] + ' with the Pico. If both match, turn the encoder until >Approve is selected, then short-click. Reject is selected first; holding rejects. If codes differ, reject.')
        elif kind == 'operation':
            self.operation_message.set_text(event['message'])
        elif kind == 'generated':
            self.busy = False
            self.entry_fields['password'].set_text(event['value'])
            self.reveal.set_active(False)
            if self.mode.get_selected() == 1:
                self.change_password.set_active(True)
            self.generator_note.set_text('Generated with Pico layout ' + event['layout'] + '. Not saved.')
            self.operation_message.set_text('Password generated locally. Send separately when ready.')
        elif kind == 'acknowledged':
            self.busy = False
            self.check_required = False
            self.operation_message.set_text('Check acknowledged. You may send another request.')
        elif kind == 'operation_error':
            self.busy = False
            self.check_required = self.check_required or event.get('uncertain', False)
            self.operation_message.set_text(event['message'])
        elif kind == 'result':
            self.busy = False
            state = event['state']
            if state == 'uncertain':
                self.check_required = True
            if event['operation'] == 'catalog':
                self.catalog_feedback = None
                self.operation_message.set_text('Refresh cancelled.')
            elif event['operation'] == 'generate':
                self.operation_message.set_text('Generation cancelled.')
            elif event['operation'] == 'pair' and state == 'paired':
                self.paired = True
                self.operation_message.set_text('Paired. Return the Pico to its main menu to save credentials.')
            elif state == 'typed':
                self.operation_message.set_text('Typing completed. Check the focused application.')
            elif state == 'saved':
                self.entry_fields['password'].set_text('')
                self.reveal.set_active(False)
                self.operation_message.set_text('Verified. Entry deleted.' if event['operation'] == 'delete' else 'Verified. The Pico saved and verified the encrypted entry.')
            else:
                self.operation_message.set_text(operation_message(event['operation'], state))
        elif kind == 'waiting':
            self.catalog_feedback = None
            self.unlocked = False
            self.clear_catalog()
            self.clear_private_fields()
            self.banner.set_text('Connected · waiting')
            self.fields['vault'].set_text('Unknown')
            self.fields['checked'].set_text('Waiting for reply')
            self.message.set_text(event['message'])
        elif kind == 'error':
            self.unlocked = False
            self.failed = True
            self.banner.set_text('Connection unavailable')
            self.message.set_text(event['message'])
            self.fields['vault'].set_text('Unknown')
        elif kind == 'closed':
            self.catalog_feedback = None
            self.clear_catalog()
            self.clear_private_fields()
            if self.busy and self.current_operation in ('save', 'update', 'manage_update', 'delete', 'type', 'restore'):
                self.check_required = True
                self.operation_message.set_text('Connection closed. The action may have completed. Check the Pico and focused application before retrying.')
            self.action_feedback = self.check_required
            self.busy = False
            self.unlocked = False
            self.paired = False
            self.entry_fields['password'].set_text('')
            self.connection = None
            self.reconnect_armed = bool(self.reconnect_allowed and self.reconnect_serial and self.reconnect.get_active())
            self.fields['vault'].set_text('Unknown')
            self.fields['checked'].set_text('—')
            self.fields['firmware'].set_text('—')
            self.fields['mode'].set_text('—')
            self.connect_button.set_label('Connect')
            self.selector.set_sensitive(True)
            if not self.failed:
                self.banner.set_text('Disconnected')
            self.refresh()
        self.update_controls()
        return GLib.SOURCE_REMOVE

    def disconnect(self):
        self.reconnect_allowed = False
        self.reconnect_armed = False
        self.reconnect_serial = None
        self.catalog_feedback = None
        self.clear_catalog()
        self.clear_private_fields()
        if self.busy and self.current_operation in ('save', 'update', 'manage_update', 'delete', 'type', 'restore'):
            self.check_required = True
            self.operation_message.set_text('Disconnected. Action outcome may be unknown. Check the Pico and focused application before retrying.')
        self.action_feedback = self.check_required
        self.busy = False
        self.unlocked = False
        self.paired = False
        self.entry_fields['password'].set_text('')
        self.generation += 1
        if self.connection is not None:
            self.connection.close()
            self.connection = None
        for key, field in self.fields.items():
            field.set_text('Unknown' if key == 'vault' else '—')
        self.banner.set_text('Disconnected')
        self.message.set_text('Choose Connect to check the Pico again.')
        self.connect_button.set_label('Connect')
        self.selector.set_sensitive(True)
        self.refresh()
        self.update_controls()

    def on_close(self, window=None):
        if self.closed:
            return False
        self.closed = True
        self.reconnect_allowed = False
        self.reconnect_armed = False
        if self.update_job is not None and not self.updating_firmware:
            self.update_job.close()
            self.update_job = None
        self.catalog_feedback = None
        self.clear_catalog()
        self.clear_private_fields()
        self.entry_fields["password"].set_text("")
        if self.timeout_id is not None:
            GLib.source_remove(self.timeout_id)
            self.timeout_id = None
        if self.connection is not None:
            self.connection.close()
        return False


    def choose_backup(self, restore):
        if self.connection is None or self.busy or not self.modern or not self.paired:
            return
        dialog = Gtk.FileChooserNative.new('Restore encrypted backup' if restore else 'Save encrypted backup', self, Gtk.FileChooserAction.OPEN if restore else Gtk.FileChooserAction.SAVE, 'Select' if restore else 'Save', 'Cancel')
        if not restore:
            dialog.set_current_name('pico-vault-backup.json')
        generation = self.generation
        dialog.connect('response', self.backup_selected, restore, generation)
        self.file_dialog = dialog
        dialog.show()

    def backup_selected(self, dialog, response, restore, generation):
        file = dialog.get_file()
        dialog.destroy()
        self.file_dialog = None
        if response != Gtk.ResponseType.ACCEPT or file is None or generation != self.generation or self.connection is None or self.busy:
            return
        path = file.get_path()
        if path is None:
            self.show_feedback('Choose a local backup file.')
            return
        if restore:
            self.clear_private_fields()
            self.clear_catalog()
        kind = 'restore' if restore else 'backup'
        if self.connection.submit(kind, {'path': path}):
            self.busy = True
            self.current_operation = kind
            self.operation_message.set_text('Approve on the Pico. Restore replaces the current vault and uses the backup PIN.' if restore else 'Approve encrypted backup export on the Pico.')
        self.update_controls()

    def update_target_changed(self, entry):
        if self.update_job is not None and not self.updating_firmware:
            self.update_job.close()
            self.update_job = None
            self.install_button.set_sensitive(False)
            self.update_status.set_text('Mount point changed. Choose the firmware ZIP again for a new dry run.')

    def choose_firmware(self, button=None):
        if self.busy or self.updating_firmware or self.demo:
            return
        self.disconnect()
        dialog = Gtk.FileChooserNative.new('Choose official firmware ZIP', self, Gtk.FileChooserAction.OPEN, 'Check update', 'Cancel')
        dialog.connect('response', self.firmware_selected)
        self.file_dialog = dialog
        dialog.show()

    def firmware_selected(self, dialog, response):
        file = dialog.get_file()
        dialog.destroy()
        self.file_dialog = None
        if response != Gtk.ResponseType.ACCEPT or file is None or self.updating_firmware:
            return
        if file.get_path() is None:
            self.update_status.set_text('Choose a local firmware ZIP.')
            return
        if self.update_job is not None:
            self.update_job.close()
            self.update_job = None
        self.install_button.set_sensitive(False)
        self.updating_firmware = True
        self.update_target.set_sensitive(False)
        self.update_status.set_text('Checking package and maintenance target. No firmware will be installed during this dry run…')
        target = self.update_target.get_text().strip()
        path = file.get_path()
        def work():
            job = None
            try:
                job = FirmwareUpdate(path, target)
                message = job.run(False)
                GLib.idle_add(self.update_finished, job, message, False, None)
            except Exception as exc:
                if job is not None:
                    job.close()
                GLib.idle_add(self.update_finished, None, str(exc), False, 'error')
        threading.Thread(target=work, daemon=True).start()
        self.update_controls()

    def install_firmware(self, button=None):
        if self.update_job is None or self.updating_firmware or self.busy:
            return
        self.disconnect()
        self.updating_firmware = True
        self.update_target.set_sensitive(False)
        self.install_button.set_sensitive(False)
        self.update_status.set_text('Installing and verifying firmware. Keep the Pico powered…')
        job = self.update_job
        def work():
            try:
                GLib.idle_add(self.update_finished, job, job.run(True), True, None)
            except Exception as exc:
                GLib.idle_add(self.update_finished, job, str(exc), True, 'error')
        threading.Thread(target=work, daemon=True).start()
        self.update_controls()

    def update_finished(self, job, message, installed, error):
        self.updating_firmware = False
        if self.closed:
            if job is not None:
                job.close()
            return GLib.SOURCE_REMOVE
        self.update_target.set_sensitive(True)
        self.update_job = job
        suffix = '\nEject visible drives and reconnect normally, then click Connect.' if installed and not error else '\nDry run passed. Click Install only when ready.' if not error else '\nNo success is confirmed. Keep maintenance mode and review before retrying.'
        self.update_status.set_text(message + suffix)
        self.install_button.set_sensitive(job is not None and not installed and error is None)
        if installed and job is not None:
            job.close()
            self.update_job = None
        self.update_controls()
        return GLib.SOURCE_REMOVE


class CompanionApplication(Gtk.Application):
    def __init__(self, demo=False):
        super().__init__(application_id='org.picovault.Companion', flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.demo = demo
        self.window = None

    def do_activate(self):
        if self.window is None:
            self.window = MainWindow(self, self.demo)
        self.window.present()
