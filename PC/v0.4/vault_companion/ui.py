from datetime import datetime
import gi

gi.require_version('Gtk', '4.0')
from gi.repository import Gio, GLib, Gtk

from vault_companion import __version__
from vault_companion.device import Connection, discover
from vault_companion.preferences import Preferences


class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, application=None, demo=False, preferences=None):
        super().__init__(application=application, title='Pico Vault Companion')
        self.set_default_size(760, 720)
        self.set_size_request(600, 480)
        self.demo = demo
        self.demo_unlocked = False
        self.devices = []
        self.connection = None
        self.generation = 0
        self.closed = False
        self.failed = False
        self.paired = False
        self.unlocked = False
        self.busy = False
        self.check_required = False
        self.current_operation = None
        self.timeout_id = None
        self.credentials = []
        self.edit_selection = None
        self.preferences = preferences if preferences is not None else Preferences()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for side in ('top', 'bottom', 'start', 'end'):
            getattr(root, 'set_margin_' + side)(22)
        self.set_child(root)
        header = Gtk.Box(spacing=12)
        title = Gtk.Label(label='Pico Vault', xalign=0, hexpand=True)
        title.add_css_class('title-1')
        header.append(title)
        header.append(Gtk.Label(label='Companion ' + __version__))
        self.banner = Gtk.Label(label='Demo · locked' if demo else 'Disconnected', xalign=0)
        self.banner.add_css_class('title-3')
        root.append(header)
        root.append(self.banner)
        picker = Gtk.Box(spacing=8)
        self.model = Gtk.StringList.new([])
        self.selector = Gtk.DropDown(model=self.model, hexpand=True)
        picker.append(self.selector)
        self.refresh_button = Gtk.Button(label='Refresh USB')
        self.refresh_button.connect('clicked', lambda button: self.refresh())
        picker.append(self.refresh_button)
        self.connect_button = Gtk.Button(label='Connect')
        self.connect_button.connect('clicked', self.toggle_connection)
        self.connect_button.add_css_class('suggested-action')
        picker.append(self.connect_button)
        root.append(picker)
        self.message = Gtk.Label(label='Connect, then unlock your Pico.', xalign=0, wrap=True)
        self.message.add_css_class('dim-label')
        root.append(self.message)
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
        toolbar = Gtk.Box(spacing=8)
        self.search = Gtk.SearchEntry(hexpand=True, placeholder_text='Search account or username')
        self.search.connect('search-changed', lambda widget: self.render_catalog())
        toolbar.append(self.search)
        self.catalog_button = Gtk.Button(label='Refresh entries')
        self.catalog_button.connect('clicked', self.refresh_catalog)
        toolbar.append(self.catalog_button)
        self.add_button = Gtk.Button(label='Add')
        self.add_button.connect('clicked', self.start_add)
        toolbar.append(self.add_button)
        browse.append(toolbar)
        self.list_note = Gtk.Label(label='Unlock and pair to browse credentials.', xalign=0, wrap=True)
        browse.append(self.list_note)
        self.entry_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.entry_list.connect('row-selected', lambda *args: self.update_controls())
        browse.append(self.entry_list)
        self.selection_label = Gtk.Label(label='Select an entry.', xalign=0, wrap=True)
        browse.append(self.selection_label)
        actions = Gtk.Box(spacing=8)
        self.edit_button = Gtk.Button(label='Edit selected')
        self.edit_button.connect('clicked', self.start_edit)
        self.delete_button = Gtk.Button(label='Delete selected')
        self.delete_button.add_css_class('destructive-action')
        self.delete_button.connect('clicked', self.delete_selected)
        actions.append(self.edit_button)
        actions.append(self.delete_button)
        browse.append(actions)
        typing = Gtk.Box(spacing=8)
        self.typing_mode = Gtk.DropDown.new_from_strings(['Username + Enter', 'Password + Enter', 'Username → Tab → password → Enter'])
        self.typing_mode.set_selected(1)
        self.typing_mode.set_hexpand(True)
        typing.append(self.typing_mode)
        typing.append(Gtk.Label(label='Delay (s)'))
        self.typing_delay = Gtk.SpinButton.new_with_range(0, 30, 1)
        self.typing_delay.set_value(self.preferences.read())
        typing.append(self.typing_delay)
        self.type_button = Gtk.Button(label='Type selected')
        self.type_button.connect('clicked', self.type_selected)
        typing.append(self.type_button)
        browse.append(typing)
        browse.append(Gtk.Label(label='Approve on the Pico, then focus the login field during the countdown. Typing follows the current keyboard focus.', xalign=0, wrap=True))
        editor = page('editor', 'Add / Edit')
        self.mode = Gtk.DropDown.new_from_strings(['Add credential', 'Update selected entry'])
        self.mode.connect('notify::selected', self.mode_changed)
        editor.append(self.mode)
        self.update_note = Gtk.Label(label='Select an entry in Credentials, then Edit selected.', xalign=0, wrap=True)
        editor.append(self.update_note)
        self.change_username = Gtk.CheckButton(label='Change username (empty clears it)')
        self.change_password = Gtk.CheckButton(label='Change password')
        for checkbox in (self.change_username, self.change_password):
            checkbox.connect('toggled', lambda *args: self.update_controls())
            editor.append(checkbox)
        self.entry_fields = {}
        self.field_boxes = {}
        for key, label, maximum in (('site', 'Account / site', 32), ('username', 'Username (optional)', 64), ('password', 'Password', 64)):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            box.append(Gtk.Label(label=label, xalign=0))
            field = Gtk.Entry(max_length=maximum)
            if key == 'password':
                field.set_visibility(False)
                field.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            self.entry_fields[key] = field
            self.field_boxes[key] = box
            box.append(field)
            editor.append(box)
        self.reveal = Gtk.CheckButton(label='Show password')
        self.reveal.connect('toggled', lambda widget: self.entry_fields['password'].set_visibility(widget.get_active()))
        editor.append(self.reveal)
        expander = Gtk.Expander(label='Password generator')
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
        self.generator_length = Gtk.SpinButton.new_with_range(1, 64, 1)
        self.generator_length.set_value(16)
        controls.append(self.generator_length)
        self.generate_button = Gtk.Button(label='Generate password')
        self.generate_button.connect('clicked', self.generate_password)
        controls.append(self.generate_button)
        generator.append(controls)
        self.generator_note = Gtk.Label(label='Uses the Pico layout. Fills the masked field; never submits.', xalign=0, wrap=True)
        generator.append(self.generator_note)
        expander.set_child(generator)
        editor.append(expander)
        self.save_button = Gtk.Button(label='Send to Pico for approval')
        self.save_button.add_css_class('suggested-action')
        self.save_button.connect('clicked', self.send_entry)
        editor.append(self.save_button)
        settings = page('settings', 'Settings')
        self.pair_button = Gtk.Button(label='Pair this computer')
        self.pair_button.connect('clicked', self.start_pairing)
        settings.append(self.pair_button)
        settings.append(Gtk.Label(label='Pairing: on the unlocked Pico open Settings → Companion PC → Pair computer. Compare the codes and approve.', xalign=0, wrap=True))
        save_preferences = Gtk.Button(label='Remember current typing delay')
        save_preferences.connect('clicked', self.save_preferences)
        settings.append(save_preferences)
        settings.append(Gtk.Label(label='The delay is configured beside Type selected. It starts after physical approval on the Pico.', xalign=0, wrap=True))
        grid = Gtk.Grid(column_spacing=24, row_spacing=12)
        self.fields = {}
        for row, (key, label) in enumerate((('firmware', 'Firmware'), ('vault', 'Vault'), ('mode', 'Mode'), ('checked', 'Last checked'))):
            grid.attach(Gtk.Label(label=label, xalign=0), 0, row, 1, 1)
            value = Gtk.Label(label='Unknown' if key == 'vault' else '—', xalign=0, selectable=True)
            grid.attach(value, 1, row, 1, 1)
            self.fields[key] = value
        settings.append(grid)
        settings.append(Gtk.Label(label='Lists account names and usernames while unlocked; stored passwords are never downloaded by this app. HID typing sends the chosen field to the focused application. Every action needs Pico approval. Use a trusted direct USB connection.', xalign=0, wrap=True))
        root.append(Gtk.Separator())
        self.operation_message = Gtk.Label(label='Ready to connect.', xalign=0, wrap=True)
        root.append(self.operation_message)
        self.cancel_button = Gtk.Button(label='Cancel pending action')
        self.cancel_button.connect('clicked', self.cancel_operation)
        root.append(self.cancel_button)
        self.check_notice = Gtk.Label(label='Previous action unconfirmed. Check the Pico and focused application before retrying.', xalign=0, wrap=True)
        self.check_notice.add_css_class('warning')
        root.append(self.check_notice)
        self.ack_button = Gtk.Button(label='I checked the result')
        self.ack_button.connect('clicked', self.acknowledge_outcome)
        root.append(self.ack_button)
        self.connect('close-request', self.on_close)
        if demo:
            self.selector.set_sensitive(False)
            self.refresh_button.set_sensitive(False)
            self.connect_button.set_label('Demo: toggle lock')
            self.fields['firmware'].set_text('2.4 (simulated)')
            self.fields['mode'].set_text('Demo')
            self.fields['vault'].set_text('Locked')
            self.message.set_text('Demo only. No serial port opens.')
        else:
            self.refresh()
            self.timeout_id = GLib.timeout_add_seconds(3, self.refresh_tick)
        self.update_controls()

    def selected_entry(self):
        row = self.entry_list.get_selected_row()
        return getattr(row, 'metadata', None) if row is not None else None

    def clear_private_fields(self):
        for field in self.entry_fields.values():
            field.set_text('')
        self.search.set_text('')
        self.reveal.set_active(False)

    def clear_catalog(self):
        self.credentials = []
        self.edit_selection = None
        self.render_catalog()
        if self.mode.get_selected() == 1:
            self.entry_fields['username'].set_text('')
            self.entry_fields['password'].set_text('')

    def render_catalog(self):
        if not hasattr(self, 'entry_list'):
            return
        while self.entry_list.get_first_child() is not None:
            self.entry_list.remove(self.entry_list.get_first_child())
        query = self.search.get_text().casefold()
        for entry in sorted(self.credentials, key=lambda item: (item['site'].casefold(), item['username'].casefold())):
            if query and query not in (entry['site'] + ' ' + entry['username']).casefold():
                continue
            row = Gtk.ListBoxRow()
            row.metadata = entry
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            for side in ('top', 'bottom', 'start', 'end'):
                getattr(content, 'set_margin_' + side)(10)
            title = Gtk.Label(label=entry['site'], xalign=0, wrap=True)
            title.add_css_class('heading')
            content.append(title)
            username = Gtk.Label(label=entry['username'] or '(no username)', xalign=0, wrap=True)
            username.add_css_class('dim-label')
            content.append(username)
            row.set_child(content)
            self.entry_list.append(row)
        self.update_controls()

    def refresh_catalog(self, button=None):
        if self.demo:
            return
        if self.connection is not None and self.unlocked and self.paired and not self.busy:
            if self.connection.submit('catalog'):
                self.current_operation = 'catalog'
                self.busy = True
                self.update_controls()

    def mode_changed(self, *args):
        if not hasattr(self, 'entry_fields'):
            return
        if self.mode.get_selected() == 1:
            selected = self.selected_entry()
            self.edit_selection = dict(selected) if selected is not None else None
            self.change_username.set_active(False)
            self.change_password.set_active(False)
            self.entry_fields['username'].set_text(selected['username'] if selected else '')
            self.entry_fields['password'].set_text('')
        else:
            self.edit_selection = None
        self.update_controls()

    def start_add(self, button=None):
        if self.busy:
            return
        self.mode.set_selected(0)
        for field in self.entry_fields.values():
            field.set_text('')
        self.reveal.set_active(False)
        self.pages.set_visible_child_name('editor')

    def start_edit(self, button=None):
        if self.busy or self.selected_entry() is None:
            return
        self.mode.set_selected(1)
        self.mode_changed()
        self.pages.set_visible_child_name('editor')

    def manage_entry(self, kind, extra=None):
        entry = self.selected_entry()
        if entry is None or self.connection is None or not self.unlocked or not self.paired or self.busy or self.check_required:
            return
        request = {'catalog': entry['catalog'], 'target': entry['target']}
        request.update(extra or {})
        if self.connection.submit(kind, request):
            self.busy = True
            self.current_operation = kind
            self.operation_message.set_text('Review ' + entry['site'] + ' on the Pico. Use Info to check its username, then approve or reject.')
            self.update_controls()

    def delete_selected(self, button=None):
        self.manage_entry('delete')

    def type_selected(self, button=None):
        self.manage_entry('type', {'mode': ('username', 'password', 'both')[self.typing_mode.get_selected()], 'delay': self.typing_delay.get_value_as_int()})

    def save_preferences(self, button=None):
        try:
            self.preferences.save(self.typing_delay.get_value_as_int())
            self.operation_message.set_text('Typing delay remembered.')
        except Exception:
            self.operation_message.set_text('Could not save the typing delay.')

    def update_controls(self):
        if not hasattr(self, 'entry_fields') or not hasattr(self, 'ack_button'):
            return
        ready = self.connection is not None and self.unlocked and not self.demo
        updating = self.mode.get_selected() == 1
        selected = self.selected_entry()
        allowed = ready and self.paired and not self.busy and not self.check_required and selected is not None
        self.edit_button.set_sensitive(selected is not None and not self.busy)
        self.delete_button.set_sensitive(allowed)
        self.type_button.set_sensitive(allowed)
        self.typing_mode.set_sensitive(not self.busy)
        self.typing_delay.set_sensitive(not self.busy)
        self.catalog_button.set_sensitive(ready and self.paired and not self.busy)
        self.add_button.set_sensitive(not self.busy)
        self.entry_list.set_sensitive(not self.busy)
        self.selection_label.set_text((selected['site'] + ' · ' + (selected['username'] or '(no username)')) if selected else 'Select an entry.')
        if updating:
            self.update_note.set_text('Editing: ' + self.edit_selection['site'] + ' · ' + (self.edit_selection['username'] or '(no username)') + '. Only checked fields change.' if self.edit_selection else 'Select an entry in Credentials, then Edit selected.')
        self.mode.set_sensitive(not self.busy)
        self.update_note.set_visible(updating)
        self.field_boxes["site"].set_visible(not updating)
        for checkbox in (self.change_username, self.change_password):
            checkbox.set_visible(updating)
            checkbox.set_sensitive(not self.busy)
        self.pair_button.set_sensitive(ready and not self.busy)
        self.pair_button.set_label('Pair again' if self.paired else 'Pair this computer')
        self.save_button.set_label('Send update for approval' if updating else 'Send to Pico for approval')
        self.save_button.set_sensitive(ready and self.paired and not self.busy and not self.check_required and (not updating or self.edit_selection is not None))
        self.cancel_button.set_sensitive(self.busy and self.connection is not None and self.current_operation != 'ack')
        for key, field in self.entry_fields.items():
            selected = not updating or (key == 'username' and self.change_username.get_active()) or (key == 'password' and self.change_password.get_active())
            field.set_sensitive(not self.busy and selected)
        self.generate_button.set_sensitive(not self.busy and (self.demo or (ready and self.paired)))
        self.generator_length.set_sensitive(not self.busy)
        for option in self.generator_groups.values():
            option.set_sensitive(not self.busy)
        self.check_notice.set_visible(self.check_required)
        self.ack_button.set_visible(self.check_required)
        self.ack_button.set_sensitive(ready and not self.busy)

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
                self.busy = True
                self.operation_message.set_text('Checking the Pico keyboard layout…')
                self.update_controls()

    def acknowledge_outcome(self, button=None):
        if self.connection is not None and self.check_required and not self.busy:
            if self.connection.submit('ack'):
                self.current_operation = 'ack'
                self.busy = True
                self.update_controls()

    def start_pairing(self, button=None):
        if self.connection is None or self.busy:
            return
        if self.connection.submit('pair'):
            self.current_operation = 'pair'
            self.busy = True
            self.operation_message.set_text('Open Settings → Companion PC → Pair computer on the Pico before clicking Pair. Waiting for its reply…')
            self.update_controls()

    def send_entry(self, button=None):
        if self.connection is None or self.busy or not self.paired or not self.unlocked or self.check_required:
            return
        updating = self.mode.get_selected() == 1
        if updating:
            if self.edit_selection is None:
                self.operation_message.set_text('Select an entry in Credentials, then Edit selected.')
                return
            entry = {}
            if self.change_username.get_active():
                entry['username'] = self.entry_fields['username'].get_text()
            if self.change_password.get_active():
                entry['password'] = self.entry_fields['password'].get_text()
            if not entry:
                self.operation_message.set_text('Select Change username and/or Change password.')
                return
            if 'password' in entry and not entry['password']:
                self.operation_message.set_text('A replacement password cannot be empty.')
                return
        else:
            entry = {key: field.get_text() for key, field in self.entry_fields.items()}
            if not entry['site'].strip() or not entry['password']:
                self.operation_message.set_text('Enter an account name and password. Username may be empty.')
                return
        if any(ord(c) < 32 or ord(c) == 127 for value in entry.values() for c in value):
            self.operation_message.set_text('Control characters are not supported.')
            return
        kind = 'manage_update' if updating else 'save'
        if updating:
            entry = {'catalog': self.edit_selection['catalog'], 'target': self.edit_selection['target'], 'changes': entry}
        if self.connection.submit(kind, entry):
            self.current_operation = kind
            self.busy = True
            self.operation_message.set_text('Waiting for approval. Check the account and changed fields on the Pico.')
            self.reveal.set_active(False)
            self.update_controls()

    def cancel_operation(self, button=None):
        if self.connection is not None:
            self.connection.cancel()
            self.operation_message.set_text('Cancelling generation…' if self.current_operation == 'generate' else 'Cancelling pairing…' if self.current_operation == 'pair' else 'Cancelling… If already approved, the save may have completed.')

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
            self.message.set_text('No Pico serial port found. Use firmware v2.4 in normal mode.')

    def refresh_tick(self):
        if self.closed:
            return GLib.SOURCE_REMOVE
        self.refresh()
        return GLib.SOURCE_CONTINUE

    def toggle_connection(self, button=None):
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
        self.failed = False
        self.generation += 1
        generation = self.generation
        self.connection = Connection(self.devices[selected], lambda event: GLib.idle_add(self.receive, generation, event))
        self.banner.set_text('Connecting…')
        self.message.set_text('Checking the Pico status interface…')
        self.fields['vault'].set_text('Unknown')
        self.connect_button.set_label('Disconnect')
        self.selector.set_sensitive(False)
        self.refresh_button.set_sensitive(False)
        self.connection.start()

    def receive(self, generation, event):
        if self.closed or generation != self.generation:
            return GLib.SOURCE_REMOVE
        kind = event['kind']
        if kind == 'connected':
            self.banner.set_text('Connected')
            self.message.set_text('Unlock on your Pico. Status updates automatically.')
            self.fields['firmware'].set_text(event['firmware'])
            self.fields['mode'].set_text('Normal')
            self.paired = event.get('paired', False)
            self.check_required = self.check_required or event.get('check_required', False)
            self.operation_message.set_text('Paired computer. Return the Pico to its main menu to save.' if self.paired else 'Unlock the Pico; open Settings → Companion PC → Pair computer, then click Pair here.')
        elif kind == 'status':
            self.banner.set_text('Connected')
            self.unlocked = event['vault'] == 'unlocked'
            if not self.unlocked:
                self.clear_catalog()
                self.clear_private_fields()
                self.operation_message.set_text('Vault locked. Unlock on the Pico to browse.')
            self.fields['vault'].set_text('Unlocked' if self.unlocked else 'Locked')
            self.fields['checked'].set_text(datetime.now().strftime('%H:%M:%S'))
            self.message.set_text('Unlock on your Pico. Status updates automatically.')
        elif kind == 'catalog_loading':
            self.busy = True
            self.current_operation = 'catalog'
            self.list_note.set_text('Loading credentials…')
        elif kind == 'catalog_clear':
            self.clear_catalog()
        elif kind == 'catalog':
            self.busy = False
            if self.unlocked:
                self.credentials = list(event['entries'])
                self.render_catalog()
                self.list_note.set_text(str(len(self.credentials)) + ' entries · account names and usernames only')
        elif kind == 'catalog_error':
            self.busy = False
            self.clear_catalog()
            self.list_note.set_text(event['message'])
        elif kind == 'pair_code':
            self.operation_message.set_text('Compare code ' + event['code'] + ' with the Pico. If both match, approve on the Pico. Otherwise reject.')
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
            if event['operation'] == 'generate':
                self.operation_message.set_text('Generation cancelled.')
            elif event['operation'] == 'pair' and state == 'paired':
                self.paired = True
                self.operation_message.set_text('Paired. Return the Pico to its main menu to save credentials.')
            elif state == 'typed':
                self.operation_message.set_text('Typed + Enter. Check the focused application.')
            elif state == 'saved':
                self.entry_fields['password'].set_text('')
                self.reveal.set_active(False)
                self.operation_message.set_text('Verified. Entry deleted.' if event['operation'] == 'delete' else 'Verified. The Pico saved and verified the encrypted entry.')
            else:
                self.operation_message.set_text({'rejected': 'Rejected on the Pico. Nothing saved.', 'cancelled': 'Request cancelled. Check the Pico if approval had already started.', 'uncertain': 'Save outcome unknown. Reboot and check the Pico before sending again.'}.get(state, 'Not completed. Check the Pico.'))
        elif kind == 'waiting':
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
            self.clear_catalog()
            self.clear_private_fields()
            if self.busy and self.current_operation in ('save', 'update', 'manage_update', 'delete', 'type'):
                self.check_required = True
                self.operation_message.set_text('Connection closed. The action may have completed. Check the Pico and focused application before retrying.')
            self.busy = False
            self.unlocked = False
            self.paired = False
            self.entry_fields['password'].set_text('')
            self.connection = None
            self.fields['vault'].set_text('Unknown')
            self.fields['checked'].set_text('—')
            self.fields['firmware'].set_text('—')
            self.fields['mode'].set_text('—')
            self.connect_button.set_label('Connect')
            self.selector.set_sensitive(True)
            self.refresh_button.set_sensitive(True)
            if not self.failed:
                self.banner.set_text('Disconnected')
            self.refresh()
        self.update_controls()
        return GLib.SOURCE_REMOVE

    def disconnect(self):
        self.clear_catalog()
        self.clear_private_fields()
        if self.busy and self.current_operation in ('save', 'update', 'manage_update', 'delete', 'type'):
            self.check_required = True
            self.operation_message.set_text('Disconnected. Action outcome may be unknown. Check the Pico and focused application before retrying.')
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
        self.refresh_button.set_sensitive(True)
        self.refresh()
        self.update_controls()

    def on_close(self, window=None):
        if self.closed:
            return False
        self.closed = True
        self.clear_catalog()
        self.clear_private_fields()
        self.entry_fields["password"].set_text("")
        if self.timeout_id is not None:
            GLib.source_remove(self.timeout_id)
            self.timeout_id = None
        if self.connection is not None:
            self.connection.close()
        return False


class CompanionApplication(Gtk.Application):
    def __init__(self, demo=False):
        super().__init__(application_id='org.picovault.Companion', flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.demo = demo
        self.window = None

    def do_activate(self):
        if self.window is None:
            self.window = MainWindow(self, self.demo)
        self.window.present()
