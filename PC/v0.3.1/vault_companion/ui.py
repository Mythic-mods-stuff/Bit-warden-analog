from datetime import datetime
import gi

gi.require_version('Gtk', '4.0')
from gi.repository import Gio, GLib, Gtk

from vault_companion import __version__
from vault_companion.device import Connection, discover


class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, application=None, demo=False):
        super().__init__(application=application, title='Pico Vault Companion')
        self.set_default_size(620, 820)
        self.set_size_request(480, 420)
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
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for side in ('top', 'bottom', 'start', 'end'):
            getattr(root, 'set_margin_' + side)(28)
        scroll = Gtk.ScrolledWindow()
        scroll.set_child(root)
        self.set_child(scroll)
        header = Gtk.Box(spacing=14)
        icon = Gtk.Image.new_from_icon_name('dialog-password-symbolic')
        icon.set_pixel_size(38)
        header.append(icon)
        heading = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        title = Gtk.Label(label='Pico Vault', xalign=0)
        title.add_css_class('title-1')
        heading.append(title)
        subtitle = Gtk.Label(label=f'Companion {__version__} · Add or update with physical approval', xalign=0)
        subtitle.add_css_class('dim-label')
        heading.append(subtitle)
        header.append(heading)
        root.append(header)
        self.banner = Gtk.Label(label='Demo — no device connected' if demo else 'Disconnected', xalign=0)
        self.banner.add_css_class('title-3')
        root.append(self.banner)
        self.message = Gtk.Label(label='Connect your Pico in normal mode, then choose Connect.', xalign=0, wrap=True)
        self.message.add_css_class('dim-label')
        root.append(self.message)
        picker = Gtk.Box(spacing=8)
        self.model = Gtk.StringList.new([])
        self.selector = Gtk.DropDown(model=self.model)
        self.selector.set_hexpand(True)
        picker.append(self.selector)
        self.refresh_button = Gtk.Button(label='Refresh')
        self.refresh_button.connect('clicked', lambda button: self.refresh())
        picker.append(self.refresh_button)
        root.append(picker)
        self.connect_button = Gtk.Button(label='Connect')
        self.connect_button.add_css_class('suggested-action')
        self.connect_button.connect('clicked', self.toggle_connection)
        root.append(self.connect_button)
        grid = Gtk.Grid(column_spacing=24, row_spacing=16)
        self.fields = {}
        for row, (key, title) in enumerate((('firmware', 'Firmware'), ('vault', 'Vault'), ('mode', 'Mode'), ('checked', 'Last checked'))):
            label = Gtk.Label(label=title, xalign=0)
            label.add_css_class('dim-label')
            value = Gtk.Label(label='Unknown' if key == 'vault' else '—', xalign=0)
            value.set_selectable(True)
            value.set_hexpand(True)
            grid.attach(label, 0, row, 1, 1)
            grid.attach(value, 1, row, 1, 1)
            self.fields[key] = value
        root.append(grid)
        root.append(Gtk.Separator())
        self.pair_button = Gtk.Button(label='Pair this computer')
        self.pair_button.connect('clicked', self.start_pairing)
        root.append(self.pair_button)
        self.mode = Gtk.DropDown.new_from_strings(['Add credential', 'Update selected entry'])
        self.mode.connect('notify::selected', lambda *args: self.update_controls())
        root.append(self.mode)
        self.update_note = Gtk.Label(label='On the Pico select an entry → Update from PC. Its account name stays unchanged. Only checked fields will change.', xalign=0, wrap=True)
        root.append(self.update_note)
        self.change_username = Gtk.CheckButton(label='Change username (empty clears it)')
        self.change_password = Gtk.CheckButton(label='Change password')
        self.change_username.connect('toggled', lambda *args: self.update_controls())
        self.change_password.connect('toggled', lambda *args: self.update_controls())
        root.append(self.change_username)
        root.append(self.change_password)
        self.entry_fields = {}
        self.field_boxes = {}
        for key, title, maximum in (('site', 'Account / site', 32), ('username', 'Username (optional)', 64), ('password', 'Password', 64)):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            box.append(Gtk.Label(label=title, xalign=0))
            field = Gtk.Entry(max_length=maximum)
            if key == 'password':
                field.set_visibility(False)
                field.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            box.append(field)
            self.entry_fields[key] = field
            self.field_boxes[key] = box
            root.append(box)
        self.reveal = Gtk.CheckButton(label='Show password')
        self.reveal.connect('toggled', lambda widget: self.entry_fields['password'].set_visibility(widget.get_active()))
        root.append(self.reveal)
        generator = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        generator.append(Gtk.Label(label='Password generator · uses the Pico keyboard layout', xalign=0))
        generator_options = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE)
        self.generator_groups = {}
        for name, title in (('lower', 'abc'), ('upper', 'ABC'), ('digits', '123'), ('symbols', 'Symbols + space'), ('german', 'German (DE only)')):
            option = Gtk.CheckButton(label=title, active=True)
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
        self.generator_note = Gtk.Label(label='Generation fills the masked password field; it does not save.', xalign=0, wrap=True)
        generator.append(self.generator_note)
        root.append(generator)
        buttons = Gtk.Box(spacing=8)
        self.save_button = Gtk.Button(label='Send to Pico for approval')
        self.save_button.add_css_class('suggested-action')
        self.save_button.connect('clicked', self.send_entry)
        buttons.append(self.save_button)
        self.cancel_button = Gtk.Button(label='Cancel request')
        self.cancel_button.connect('clicked', self.cancel_operation)
        buttons.append(self.cancel_button)
        root.append(buttons)
        self.operation_message = Gtk.Label(label='Connect first, then unlock the Pico to pair or save.', xalign=0, wrap=True)
        root.append(self.operation_message)
        self.check_notice = Gtk.Label(label='Check the Pico: the previous save may have completed. Inspect it before sending again.', xalign=0, wrap=True)
        self.check_notice.add_css_class('warning')
        root.append(self.check_notice)
        self.ack_button = Gtk.Button(label='I checked the Pico')
        self.ack_button.connect('clicked', self.acknowledge_outcome)
        root.append(self.ack_button)
        note = Gtk.Label(label='Each save needs approval on the Pico. This app cannot read stored passwords or unlock your vault. Use a trusted direct USB connection.', xalign=0, wrap=True)
        note.add_css_class('dim-label')
        root.append(note)
        self.connect('close-request', self.on_close)
        if demo:
            self.selector.set_sensitive(False)
            self.refresh_button.set_sensitive(False)
            self.connect_button.set_label('Demo: toggle displayed status')
            self.fields['firmware'].set_text('2.3 (simulated)')
            self.fields['mode'].set_text('Demo')
            self.fields['vault'].set_text('Locked')
            self.message.set_text('Simulated status only. No serial port is opened.')
        else:
            self.refresh()
            self.timeout_id = GLib.timeout_add_seconds(3, self.refresh_tick)

        self.update_controls()

    def update_controls(self):
        if not hasattr(self, 'entry_fields') or not hasattr(self, 'ack_button'):
            return
        ready = self.connection is not None and self.unlocked and not self.demo
        updating = self.mode.get_selected() == 1
        self.mode.set_sensitive(not self.busy)
        self.update_note.set_visible(updating)
        self.field_boxes["site"].set_visible(not updating)
        for checkbox in (self.change_username, self.change_password):
            checkbox.set_visible(updating)
            checkbox.set_sensitive(not self.busy)
        self.pair_button.set_sensitive(ready and not self.busy)
        self.pair_button.set_label('Pair again' if self.paired else 'Pair this computer')
        self.save_button.set_label('Send update for approval' if updating else 'Send to Pico for approval')
        self.save_button.set_sensitive(ready and self.paired and not self.busy and not self.check_required)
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
        kind = 'update' if updating else 'save'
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
            self.message.set_text('No Pico serial port found. Use firmware v2.3 in normal mode.')

    def refresh_tick(self):
        if self.closed:
            return GLib.SOURCE_REMOVE
        self.refresh()
        return GLib.SOURCE_CONTINUE

    def toggle_connection(self, button=None):
        if self.demo:
            self.demo_unlocked = not self.demo_unlocked
            self.fields['vault'].set_text('Unlocked' if self.demo_unlocked else 'Locked')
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
            self.fields['vault'].set_text('Unlocked' if self.unlocked else 'Locked')
            self.fields['checked'].set_text(datetime.now().strftime('%H:%M:%S'))
            self.message.set_text('Unlock on your Pico. Status updates automatically.')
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
            elif state == 'saved':
                self.entry_fields['password'].set_text('')
                self.reveal.set_active(False)
                self.operation_message.set_text('Verified. The Pico saved and verified the encrypted entry.')
            else:
                self.operation_message.set_text({'rejected': 'Rejected on the Pico. Nothing saved.', 'cancelled': 'Request cancelled. Check the Pico if approval had already started.', 'uncertain': 'Save outcome unknown. Reboot and check the Pico before sending again.'}.get(state, 'Not completed. Check the Pico.'))
        elif kind == 'waiting':
            self.unlocked = False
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
            if self.busy and self.current_operation in ('save', 'update'):
                self.check_required = True
                self.operation_message.set_text('Connection closed. Check the Pico before sending again; the save may have completed.')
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
        if self.busy and self.current_operation in ('save', 'update'):
            self.check_required = True
            self.operation_message.set_text('Disconnected. Save outcome may be unknown. Check the Pico before sending again.')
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
