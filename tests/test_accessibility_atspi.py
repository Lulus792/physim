"""Independent AT-SPI consumer; discovers the real rendered fixture via the registry."""

import argparse, json, os, subprocess, sys, time
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--fixture", required=True)
p.add_argument("--work", required=True, type=Path)
p.add_argument("--inner", action="store_true")
p.add_argument("--late-document-blur",action="store_true",help="Replay a late loss before reading-focus publication; actual OS focus remains required")
a = p.parse_args()
a.work.mkdir(parents=True, exist_ok=True)
if not a.inner:
    environment = dict(os.environ, GSETTINGS_BACKEND="memory")
    # Keep the original real-window scenario, then add the deterministic loss
    # replay in a fresh process/private bus. The existing default CI case runs both.
    for late in ([True] if a.late_document_blur else [False,True]):
        work=a.work if not late or a.late_document_blur else a.work/'late-document-blur'
        command=['dbus-run-session','--','/usr/bin/python3',str(Path(__file__).resolve()),
                 '--fixture',str(Path(a.fixture).resolve()),'--work',str(work.resolve()),'--inner']
        if late:command+=['--late-document-blur']
        result=subprocess.call(command,env=environment)
        if result:raise SystemExit(result)
    raise SystemExit(0)
import dbus

bus = dbus.SessionBus()
status = bus.get_object("org.a11y.Bus", "/org/a11y/bus")
properties = dbus.Interface(status, "org.freedesktop.DBus.Properties")
properties.Set("org.a11y.Status", "IsEnabled", dbus.Boolean(True))
# X11 also advertises a bus on its root window. Pin the private test bus before
# libatspi is imported, so simultaneous displays/tests cannot redirect queries.
os.environ["AT_SPI_BUS_ADDRESS"] = str(dbus.Interface(status, "org.a11y.Bus").GetAddress())
import pyatspi
from gi.repository import GLib

env = dict(os.environ)
env["NO_AT_BRIDGE"] = "0"
env["LIBGL_ALWAYS_SOFTWARE"] = "1"
env["PHYSIM_A11Y_TRACE"] = "1"
stdout = (a.work / "fixture.stdout").open("wb")
stderr = (a.work / "fixture.stderr").open("wb")
process = subprocess.Popen(
    [a.fixture]+(['--late-document-blur'] if a.late_document_blur else []), stdin=subprocess.PIPE, stdout=stdout, stderr=stderr, env=env
)
events = []
checks = []
discovery = []


def pump():
    context = GLib.MainContext.default()
    while context.pending():
        context.iteration(False)


def wait(fn, label, seconds=15):
    end = time.monotonic() + seconds
    last = None
    while time.monotonic() < end:
        pump()
        if process.poll() is not None:
            raise AssertionError(
                f"fixture exited {process.returncode}: " + (a.work / "fixture.stderr").read_text()
            )
        try:
            value = fn()
            if value:
                return value
        except Exception as error:
            last = repr(error)
        time.sleep(0.03)
    raise AssertionError(label + ": " + str(last))


def app_find():
    desktop = pyatspi.Registry.getDesktop(0)
    observed = []
    for app in desktop:
        observed.append({"name": app.name, "pid": app.get_process_id()})
        if app.name == "Physim" and app.get_process_id() == process.pid:
            return app
    if not discovery or discovery[-1] != observed:
        discovery.append(observed)
    address = dbus.Interface(
        bus.get_object("org.a11y.Bus", "/org/a11y/bus"), "org.a11y.Bus"
    ).GetAddress()
    raw_bus = dbus.bus.BusConnection(address)
    children = dbus.Interface(
        raw_bus.get_object("org.a11y.atspi.Registry", "/org/a11y/atspi/accessible/root"),
        "org.a11y.atspi.Accessible",
    ).GetChildren()
    raw = []
    for name, path in children:
        proxy = raw_bus.get_object(name, path)
        props = dbus.Interface(proxy, "org.freedesktop.DBus.Properties")
        raw.append(
            {
                "bus": str(name),
                "path": str(path),
                "name": str(props.Get("org.a11y.atspi.Accessible", "Name")),
            }
        )
    if raw:
        discovery.append({"raw": raw})
    raw_bus.close()
    return None


def named(parent, name):
    for child in parent:
        if child.name == name:
            return child
    return None


def showing(node):
    return node.getState().contains(pyatspi.STATE_SHOWING)


def enabled(node):
    return node.getState().contains(pyatspi.STATE_ENABLED)


def event(e):
    record={"type":e.type,"detail1":e.detail1,"detail2":e.detail2}
    if e.type.startswith('window:') or e.type.startswith('object:state-changed:active'):
        record['source']=e.source.name
    if e.type.startswith('object:text-changed'):record['text']=str(e.any_data)
    events.append(record)


pyatspi.Registry.registerEventListener(
    event, "object:children-changed", "object:state-changed", "object:bounds-changed", "object:property-change", "object:text-changed", "window:activate", "window:deactivate"
)
try:
    app = wait(app_find, "registered application")
    assert app.getRole() == pyatspi.ROLE_APPLICATION
    wa = wait(lambda: named(app, "Physim AT-SPI A"), "first window")
    wb = wait(lambda: named(app, "Physim AT-SPI B"), "second window")
    assert app.childCount == 2
    button = wait(lambda: named(wa, "Öffnen …"), "first native button")
    other = wait(lambda: named(wb, "Öffnen …"), "second native button")
    text = wait(lambda: named(wa, "Bereit 🌍"), "native UTF-8 text")
    assert button.getRole() == pyatspi.ROLE_PUSH_BUTTON and text.getRole() == pyatspi.ROLE_LABEL
    assert button.getApplication() == app and other.getApplication() == app
    before = button.queryComponent().getExtents(pyatspi.WINDOW_COORDS)
    assert before.width > 0 and before.height == 24
    assert showing(button) and enabled(button) and enabled(other)
    assert button.queryAction().nActions == 1 and button.queryAction().getName(0) == "click"
    def active(node):
        node.clearCache()
        return node.getState().contains(pyatspi.STATE_ACTIVE)

    # Use the public native focus operation to switch actual SDL windows. Orca
    # rejects control focus from a frame which does not publish ACTIVE.
    for target, previous, control in [(wb, wa, other), (wa, wb, button), (wb, wa, other)]:
        assert control.queryComponent().grabFocus()
        wait(lambda: active(target) and not active(previous), 'exclusive active native frame')
        assert not active(control) and not active(app)
        wait(lambda: any(e['type']=='window:activate' and e.get('source')==target.name for e in events),
             'window activation announcement')
    for window in (wa, wb):
        wait(lambda: any(e['type']=='window:deactivate' and e.get('source')==window.name for e in events),
             'window deactivation announcement')
        wait(lambda: any(e['type']=='object:state-changed:active' and e['detail1']==0 and
                         e.get('source')==window.name for e in events), 'active state loss announcement')
    checks.append('exclusive active window states and activation/deactivation events through native focus')
    address = dbus.Interface(
        bus.get_object("org.a11y.Bus", "/org/a11y/bus"), "org.a11y.Bus"
    ).GetAddress()
    raw_bus = dbus.bus.BusConnection(address)
    refs = dbus.Interface(
        raw_bus.get_object("org.a11y.atspi.Registry", "/org/a11y/atspi/accessible/root"),
        "org.a11y.atspi.Accessible",
    ).GetChildren()
    provider = next(
        str(name)
        for name, path in refs
        if dbus.Interface(raw_bus.get_object(name, path), "org.freedesktop.DBus.Properties").Get(
            "org.a11y.atspi.Accessible", "Name"
        )
        == "Physim"
    )
    cache = dbus.Interface(
        raw_bus.get_object(provider, "/org/a11y/atspi/cache"), "org.a11y.atspi.Cache"
    ).GetItems()
    assert len(cache) == 23 and sum(int(item[7]) == 43 for item in cache) == 2
    object_path = next(str(item[0][1]) for item in cache if str(item[6]) == "Öffnen …")
    process.stdin.write(b'd');process.stdin.flush()
    reader=wait(lambda:named(wa,'Lesetext θ🌍'),'native document child')
    assert reader.getRole()==pyatspi.ROLE_DOCUMENT_TEXT and reader.parent==wa and reader.childCount==0
    source='A θ🌍 é. Next!\nLast\n'
    document=reader.queryText()
    assert document.characterCount==len(source) and document.getText(0,-1)==source
    assert document.getText(2,4)=='θ🌍' and document.getCharacterAtOffset(3)==ord('🌍')
    assert document.caretOffset==-1 and document.getNSelections()==0 and not document.setCaretOffset(0)
    assert reader.getState().contains(pyatspi.STATE_FOCUSABLE)
    assert reader.queryComponent().grabFocus()
    wait(lambda: reader.getState().contains(pyatspi.STATE_FOCUSED), 'native reading document focus')
    if a.late_document_blur:
        assert 'TEST LATE HOST BLUR: replayed=1 reading-update=1' in (a.work/'fixture.stderr').read_text()
        checks.append('replayed late host loss retains reading target; actual native host focus confirmed')
        # Move the real host focus away and back after completion, without a
        # second document request. An inactive reader must never report focus.
        wait(lambda:active(wa) and not active(wb),'reader activated actual native frame')
        process.stdin.write(b'B');process.stdin.flush()
        wait(lambda:active(wb) and not active(wa),'actual peer host activation')
        wait(lambda:not reader.getState().contains(pyatspi.STATE_FOCUSED),'inactive reader has no native focus')
        process.stdin.write(b'A');process.stdin.flush()
        wait(lambda:active(wa) and not active(wb),'actual reader host reactivation')
        wait(lambda:reader.getState().contains(pyatspi.STATE_FOCUSED),'reading target restored without another focus request')
        checks.append('real native host roundtrip preserves logical reading target, hides inactive focus and restores it without another request')
    assert not button.getState().contains(pyatspi.STATE_FOCUSED)
    assert button.queryComponent().grabFocus()
    wait(lambda: not reader.getState().contains(pyatspi.STATE_FOCUSED), 'document yields focus to control')
    checks.append('native document focus request and exclusive transfer back to control')
    cache_with_text=dbus.Interface(raw_bus.get_object(provider,'/org/a11y/atspi/cache'),'org.a11y.atspi.Cache').GetItems()
    document_path=next(str(item[0][1]) for item in cache_with_text if int(item[7])==94)
    assert len(cache_with_text)==24
    text_proxy=dbus.Interface(raw_bus.get_object(provider,document_path),'org.a11y.atspi.Text')
    chars,start,end=text_proxy.GetStringAtOffset(dbus.Int32(3),dbus.UInt32(0))
    assert str(chars)=='🌍' and (start,end)==(3,4)
    assert tuple(text_proxy.GetTextAtOffset(dbus.Int32(2),dbus.UInt32(1)))==('θ🌍 ',2,5)
    assert tuple(text_proxy.GetTextBeforeOffset(dbus.Int32(0),dbus.UInt32(5)))==('',0,0)
    rectangle=tuple(map(int,text_proxy.GetCharacterExtents(dbus.Int32(3),dbus.UInt32(1))))
    x,y,width,height=rectangle
    assert width>0 and height==16 and int(text_proxy.GetOffsetAtPoint(dbus.Int32(x+width//2),dbus.Int32(y+height//2),dbus.UInt32(1)))==3
    assert text_proxy.ScrollSubstringTo(dbus.Int32(3),dbus.Int32(4),dbus.UInt32(0))
    wait(lambda:'TEXT SCROLL A 4' in (a.work/'fixture.stdout').read_text(),'native scalar-to-byte reveal delivery')
    assert dict(text_proxy.GetDefaultAttributeSet())=={}
    for method,signature,arguments in [
        ('GetText','ii',(dbus.Int32(-1),dbus.Int32(3))),
        ('GetText','ii',(dbus.Int32(5),dbus.Int32(2))),
        ('GetText','ii',(dbus.Int32(0),dbus.Int32(len(source)+1))),
        ('GetText','ss',(dbus.String('0'),dbus.String('1'))),
        ('GetStringAtOffset','iu',(dbus.Int32(2),dbus.UInt32(99))),
    ]:
        try:
            raw_bus.call_blocking(provider,document_path,'org.a11y.atspi.Text',method,signature,arguments,timeout=5)
            raise AssertionError('invalid text RPC accepted: '+method)
        except dbus.exceptions.DBusException as error:
            assert error.get_dbus_name()=='org.freedesktop.DBus.Error.InvalidArgs'
    process.stdin.write(b'u');process.stdin.flush()
    wait(lambda:reader.name=='Neuer Lesetext β😀' and document.getText(0,-1)=='Neu β😀\n','document text/name update')
    wait(lambda:any(e['type'].startswith('object:text-changed:insert') for e in events),'text changed event')
    wait(lambda:any(e['type'].startswith('object:text-changed:delete') and e.get('text')==source and
                    e['detail1']==0 and e['detail2']==len(source) for e in events),'exact previous-text deletion event')
    wait(lambda:any(e['type'].startswith('object:text-changed:insert') and e.get('text')=='Neu β😀\n' and
                    e['detail1']==0 and e['detail2']==len('Neu β😀\n') for e in events),'exact new-text insertion event')
    process.stdin.write(b'x');process.stdin.flush()
    wait(lambda:named(wa,'Neuer Lesetext β😀') is None,'removed document cache')
    try:
        document.getText(0,-1)
        raise AssertionError('removed document remained readable')
    except (GLib.Error,dbus.exceptions.DBusException):
        pass
    process.stdin.write(b'd');process.stdin.flush()
    reader=wait(lambda:named(wa,'Lesetext θ🌍'),'replacement document child')
    cache_with_text=dbus.Interface(raw_bus.get_object(provider,'/org/a11y/atspi/cache'),'org.a11y.atspi.Cache').GetItems()
    replacement_path=next(str(item[0][1]) for item in cache_with_text if int(item[7])==94)
    assert replacement_path!=document_path
    try:
        raw_bus.call_blocking(provider,document_path,'org.a11y.atspi.Text','GetText','ii',(dbus.Int32(0),dbus.Int32(-1)),timeout=5)
        raise AssertionError('old document identity revived')
    except dbus.exceptions.DBusException as error:
        assert error.get_dbus_name()=='org.a11y.atspi.Error.Defunct'
    document=reader.queryText()
    process.stdin.write(b'f');process.stdin.flush()
    entry=wait(lambda:named(wa,'Suchfeld θ'),'first native entry')
    entry_b=wait(lambda:named(wb,'Suchfeld θ'),'independent native entry')
    assert entry.getRole()==pyatspi.ROLE_ENTRY and entry.getState().contains(pyatspi.STATE_EDITABLE)
    editable=entry.queryEditableText();edit_text=entry.queryText()
    assert editable.setTextContents('A θ🌍 B')
    wait(lambda:edit_text.getText(0,-1)=='A θ🌍 B','entry value delivery')
    assert entry_b.queryText().getText(0,-1)=='' and edit_text.characterCount==6
    assert edit_text.addSelection(2,4)
    wait(lambda:edit_text.getNSelections()==1 and tuple(edit_text.getSelection(0))==(2,4),'native scalar selection')
    assert edit_text.caretOffset==4
    assert edit_text.removeSelection(0)
    wait(lambda:edit_text.getNSelections()==0,'selection removal')
    assert edit_text.setCaretOffset(2)
    wait(lambda:edit_text.caretOffset==2,'scalar caret movement')
    assert editable.insertText(2,'β',len('β'.encode('utf-8')))
    wait(lambda:edit_text.getText(0,-1)=='A βθ🌍 B','UTF-8 insertion at a scalar position')
    assert editable.deleteText(2,3)
    wait(lambda:edit_text.getText(0,-1)=='A θ🌍 B','scalar deletion')
    edit_cache=dbus.Interface(raw_bus.get_object(provider,'/org/a11y/atspi/cache'),'org.a11y.atspi.Cache').GetItems()
    entry_path=next(str(item[0][1]) for item in edit_cache if str(item[6])=='Suchfeld θ' and tuple(item[2])==tuple(
        next(item[0] for item in edit_cache if str(item[6])=='Physim AT-SPI A')))
    edit_proxy=dbus.Interface(raw_bus.get_object(provider,entry_path),'org.a11y.atspi.EditableText')
    text_proxy_edit=dbus.Interface(raw_bus.get_object(provider,entry_path),'org.a11y.atspi.Text')
    assert text_proxy_edit.ScrollSubstringTo(dbus.Int32(2),dbus.Int32(2),dbus.UInt32(6))
    edit_proxy.CopyText(dbus.Int32(2),dbus.Int32(4))
    wait(lambda:editable.pasteText(6),'copy delivered before accepting paste')
    wait(lambda:edit_text.getText(0,-1)=='A θ🌍 Bθ🌍','UI-thread clipboard copy/paste')
    assert editable.cutText(6,8)
    wait(lambda:edit_text.getText(0,-1)=='A θ🌍 B','UI-thread clipboard cut')
    assert editable.pasteText(0)
    wait(lambda:edit_text.getText(0,-1)=='θ🌍A θ🌍 B','cut content preserved in clipboard')
    assert not editable.setTextContents('x'*128)
    for method,signature,arguments in [
        ('InsertText','isi',(dbus.Int32(0),dbus.String('🌍'),dbus.Int32(1))),
        ('DeleteText','ii',(dbus.Int32(3),dbus.Int32(2))),
    ]:
        try:
            raw_bus.call_blocking(provider,entry_path,'org.a11y.atspi.EditableText',method,signature,arguments,timeout=5)
            raise AssertionError('invalid editable RPC accepted')
        except dbus.exceptions.DBusException as error:
            assert error.get_dbus_name()=='org.freedesktop.DBus.Error.InvalidArgs'
    process.stdin.write(b'j');process.stdin.flush()
    wait(lambda:not enabled(entry),'disabled entry')
    assert not editable.setTextContents('blocked') and not edit_text.setCaretOffset(0)
    process.stdin.write(b'l');process.stdin.flush();wait(lambda:enabled(entry),'reenabled entry')
    process.stdin.write(b'z');process.stdin.flush();wait(lambda:named(wa,'Suchfeld θ') is None,'removed entry')
    try:
        editable.setTextContents('stale')
        raise AssertionError('removed entry accepted a write')
    except GLib.Error:
        pass
    proxy = raw_bus.get_object(provider, object_path)
    for iface, method, signature, args, expected in [
        (
            "org.a11y.atspi.Action",
            "DoAction",
            "s",
            (dbus.String("wrong"),),
            "org.freedesktop.DBus.Error.InvalidArgs",
        ),
        (
            "org.a11y.atspi.Action",
            "DoAction",
            "i",
            (dbus.Int32(-1),),
            "org.freedesktop.DBus.Error.InvalidArgs",
        ),
        (
            "org.a11y.atspi.Component",
            "GetExtents",
            "u",
            (dbus.UInt32(99),),
            "org.freedesktop.DBus.Error.NotSupported",
        ),
        (
            "org.freedesktop.DBus.Properties",
            "Set",
            "ssv",
            (
                dbus.String("org.a11y.atspi.Accessible"),
                dbus.String("Name"),
                dbus.String("changed", variant_level=1),
            ),
            "org.freedesktop.DBus.Error.PropertyReadOnly",
        ),
    ]:
        try:
            raw_bus.call_blocking(provider, object_path, iface, method, signature, args, timeout=5)
            raise AssertionError("invalid RPC accepted")
        except dbus.exceptions.DBusException as error:
            assert error.get_dbus_name() == expected, (method, error)
    assert button.name == "Öffnen …"
    for path in [
        "/org/a11y/atspi/accessible/w0",
        "/org/a11y/atspi/accessible/w4294967296",
        "/org/a11y/atspi/accessible/w1/n18446744073709551616",
        "/org/a11y/atspi/accessible/w01",
        "/org/a11y/atspi/accessible/w1/n0",
    ]:
        try:
            raw_bus.call_blocking(
                provider, path, "org.a11y.atspi.Accessible", "GetRole", "", (), timeout=5
            )
            raise AssertionError("invalid object path accepted")
        except dbus.exceptions.DBusException as error:
            assert error.get_dbus_name() == "org.a11y.atspi.Error.Defunct"
    local = button.queryComponent().getExtents(pyatspi.WINDOW_COORDS)
    assert (
        wa.queryComponent().getAccessibleAtPoint(local.x + 1, local.y + 1, pyatspi.WINDOW_COORDS)
        == button
    )
    screen_hit = button.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
    assert (
        wa.queryComponent().getAccessibleAtPoint(
            screen_hit.x + 1, screen_hit.y + 1, pyatspi.DESKTOP_COORDS
        )
        == button
    )
    assert (
        wa.queryComponent().getAccessibleAtPoint(
            screen_hit.x + 1,
            screen_hit.y + 1,
            2,  # AT-SPI parent coordinates; legacy PyAT-SPI exports only screen/window.
        )
        == button
    )
    slider = wait(lambda: named(wa, "Winkel θ"), "native scalar control")
    peer_slider = wait(lambda: named(wb, "Winkel θ"), "independent scalar control")
    assert slider.getRole() == pyatspi.ROLE_SLIDER
    assert slider.getState().contains(pyatspi.STATE_EDITABLE)
    value_iface = slider.queryValue()
    assert value_iface.minimumValue == -1 and value_iface.maximumValue == 1
    assert value_iface.minimumIncrement == 0.25 and value_iface.currentValue == 0.5
    scalar_path = next(str(item[0][1]) for item in cache if str(item[6]) == "Winkel θ")
    scalar_props = dbus.Interface(raw_bus.get_object(provider, scalar_path), "org.freedesktop.DBus.Properties")
    snapshot = scalar_props.GetAll("org.a11y.atspi.Value")
    assert snapshot["CurrentValue"] == 0.5 and snapshot["MinimumIncrement"] == 0.25
    scalar_props.Set("org.a11y.atspi.Value", "CurrentValue", dbus.Double(0.75))
    wait(lambda: value_iface.currentValue == 0.75, "scalar value delivery")
    wait(lambda: "VALUE A 0.75" in (a.work / "fixture.stdout").read_text(), "actual rendered scalar")
    assert peer_slider.queryValue().currentValue == 0.5
    wait(lambda: any(e["type"].startswith("object:property-change") for e in events), "scalar value notification")
    for bad in (dbus.Double(float("nan")), dbus.Double(2), dbus.String("0.5")):
        try:
            scalar_props.Set("org.a11y.atspi.Value", "CurrentValue", bad)
            raise AssertionError("Invalid scalar request accepted")
        except dbus.DBusException as error:
            assert error.get_dbus_name() == "org.freedesktop.DBus.Error.InvalidArgs"
    assert value_iface.currentValue == 0.75
    try:
        text.queryAction()
        raise AssertionError("static text advertises Action")
    except NotImplementedError:
        pass
    checkbox = wait(lambda: named(wa, "Vektoren"), "native checkbox")
    other_checkbox = wait(lambda: named(wb, "Vektoren"), "other window checkbox")
    assert checkbox.getRole() == pyatspi.ROLE_CHECK_BOX
    assert checkbox.getState().contains(pyatspi.STATE_CHECKABLE)
    assert not checkbox.getState().contains(pyatspi.STATE_CHECKED)
    assert checkbox.queryAction().nActions == 1 and checkbox.queryAction().getName(0) == "toggle"
    assert checkbox.queryAction().doAction(0)
    wait(lambda: checkbox.getState().contains(pyatspi.STATE_CHECKED), "checked notification")
    wait(lambda: "TOGGLE A 1 1" in (a.work / "fixture.stdout").read_text(), "actual checkbox value")
    assert not other_checkbox.getState().contains(pyatspi.STATE_CHECKED)
    assert checkbox.queryAction().doAction(0)
    wait(lambda: not checkbox.getState().contains(pyatspi.STATE_CHECKED), "unchecked notification")
    wait(lambda: "TOGGLE A 2 0" in (a.work / "fixture.stdout").read_text(), "second checkbox value")
    assert sum(int(item[7]) == 7 for item in cache) == 2
    group = wait(lambda: named(wa, "Darstellung"), "radio group")
    code_group = wait(lambda: named(wa, "Code"), "independent group")
    radio = wait(lambda: named(group, "22 px"), "radio child")
    peer = wait(lambda: named(group, "16 px"), "selected peer")
    assert group.getRole() == pyatspi.ROLE_GROUPING and group.childCount == 2
    assert radio.getRole() == pyatspi.ROLE_RADIO_BUTTON and radio.parent == group
    assert radio.getIndexInParent() == 1 and peer.getIndexInParent() == 0
    assert peer.getState().contains(pyatspi.STATE_CHECKED) and not radio.getState().contains(
        pyatspi.STATE_CHECKED
    )
    assert radio.queryAction().getName(0) == "select" and radio.queryAction().doAction(0)
    wait(
        lambda: radio.getState().contains(pyatspi.STATE_CHECKED)
        and not peer.getState().contains(pyatspi.STATE_CHECKED),
        "exclusive radio selection",
    )
    wait(
        lambda: "CHOICE A 0 1" in (a.work / "fixture.stdout").read_text(), "actual radio selection"
    )
    assert named(code_group, "16 px").getState().contains(pyatspi.STATE_CHECKED)
    assert named(named(wb, "Darstellung"), "16 px").getState().contains(pyatspi.STATE_CHECKED)
    assert radio.queryAction().doAction(0)
    time.sleep(0.08)
    pump()
    assert radio.getState().contains(pyatspi.STATE_CHECKED)
    rwindow = radio.queryComponent().getExtents(pyatspi.WINDOW_COORDS)
    gwindow = group.queryComponent().getExtents(pyatspi.WINDOW_COORDS)
    rparent = radio.queryComponent().getExtents(2)
    assert rparent.x == rwindow.x - gwindow.x and rparent.y == rwindow.y - gwindow.y
    assert (
        group.queryComponent().getAccessibleAtPoint(
            rwindow.x + 1, rwindow.y + 1, pyatspi.WINDOW_COORDS
        )
        == radio
    )
    pwindow = peer.queryComponent().getExtents(pyatspi.WINDOW_COORDS)
    assert pwindow.x + pwindow.width + 1 < rwindow.x, "fixture needs an actual gap between options"
    assert (
        group.queryComponent().getAccessibleAtPoint(
            pwindow.x + pwindow.width + 1, rwindow.y + 1, pyatspi.WINDOW_COORDS
        )
        == group
    )
    assert peer.queryAction().doAction(0)
    wait(
        lambda: peer.getState().contains(pyatspi.STATE_CHECKED)
        and not radio.getState().contains(pyatspi.STATE_CHECKED),
        "reverse radio selection",
    )
    wait(
        lambda: "CHOICE A 0 0" in (a.work / "fixture.stdout").read_text(),
        "actual reverse radio selection",
    )
    assert (
        sum(int(item[7]) == 44 for item in cache) == 8
        and sum(int(item[7]) == 99 for item in cache) == 4
    )
    try:
        group.queryAction()
        raise AssertionError("group advertises Action")
    except NotImplementedError:
        pass
    assert checkbox.queryComponent().grabFocus()
    wait(lambda: checkbox.getState().contains(pyatspi.STATE_FOCUSED), "actual keyboard focus")
    assert checkbox.getState().contains(pyatspi.STATE_FOCUSABLE)
    assert not button.getState().contains(pyatspi.STATE_FOCUSED)
    assert not text.queryComponent().grabFocus() and not group.queryComponent().grabFocus()
    process.stdin.write(b"k")
    process.stdin.flush()
    wait(
        lambda: "TOGGLE A 3 1" in (a.work / "fixture.stdout").read_text(),
        "keyboard activation of focused checkbox",
    )
    assert checkbox.queryAction().doAction(0)
    wait(lambda: "TOGGLE A 4 0" in (a.work / "fixture.stdout").read_text(), "restore checkbox")
    assert button.queryAction().doAction(0)
    wait(lambda: "PRESS A 1" in (a.work / "fixture.stdout").read_text(), "real UI press delivery")
    wait(lambda: not enabled(button), "disabled state notification")
    assert not button.queryAction().doAction(0)
    assert not checkbox.queryAction().doAction(0)
    assert not checkbox.queryComponent().grabFocus()
    try:
        scalar_props.Set("org.a11y.atspi.Value", "CurrentValue", dbus.Double(0))
        raise AssertionError("Disabled scalar request accepted")
    except dbus.DBusException:
        pass
    assert not radio.queryAction().doAction(0)
    assert enabled(other)
    assert other.queryAction().doAction(0)
    wait(
        lambda: "PRESS B 1" in (a.work / "fixture.stdout").read_text(),
        "second window independent action",
    )
    process.stdin.write(b"e")
    process.stdin.flush()
    wait(lambda: enabled(button), "reenabled state notification")
    process.stdin.write(b"h")
    process.stdin.flush()
    wait(lambda: not showing(button), "hidden window state notification")
    wait(lambda: not active(wa), "hidden window loses active state")
    wait(lambda:not showing(reader),'hidden document state')
    assert document.getText(0,-1)==source
    hidden_proxy=dbus.Interface(raw_bus.get_object(provider,replacement_path),'org.a11y.atspi.Text')
    assert tuple(map(int,hidden_proxy.GetCharacterExtents(dbus.Int32(3),dbus.UInt32(1))))==(0,0,0,0)
    assert not hidden_proxy.ScrollSubstringTo(dbus.Int32(3),dbus.Int32(4),dbus.UInt32(0))
    assert not button.queryAction().doAction(0)
    assert not checkbox.queryAction().doAction(0)
    assert not radio.queryAction().doAction(0)
    process.stdin.write(b"s")
    process.stdin.flush()
    wait(lambda: showing(button), "shown window state notification")
    wait(lambda:showing(reader) and document.getText(0,-1)==source,'restored document content')
    screen = button.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
    process.stdin.write(b"m")
    process.stdin.flush()
    wait(
        lambda: button.queryComponent().getExtents(pyatspi.DESKTOP_COORDS).x != screen.x,
        "screen geometry update",
    )
    process.stdin.write(b"r")
    process.stdin.flush()
    wait(lambda: named(wa, "Öffnen …") is None, "removed control cache invalidation")
    wait(lambda: named(wa, "Vektoren") is None, "removed checkbox")
    wait(lambda: named(wa, "Darstellung") is None, "removed group")
    try:
        assert not radio.queryAction().doAction(0)
    except (GLib.Error, NotImplementedError):
        pass
    try:
        assert not checkbox.queryAction().doAction(0)
    except (GLib.Error, NotImplementedError):
        pass
    try:
        result = button.queryAction().doAction(0)
        assert not result
    except (GLib.Error, NotImplementedError):
        pass
    process.stdin.write(b"c")
    process.stdin.flush()
    wait(lambda: app.childCount == 1, "window unregister notification")
    assert "PRESS A 2" not in (a.work / "fixture.stdout").read_text()
    checks = [
        "entry/Text/EditableText roles, two independent values, scalar caret/selection, byte-count insertion, deletion, clipboard UI delivery and invalid/disabled/removed write rejection",
        "document role and full Unicode text, scalar offsets/ranges, native glyph geometry and reveal, read-only caret/selection, text/name events, removed/replacement identities and invalid RPC rejection",
        "checkbox role, actual two-way toggle, checked events and independent windows",
        "slider role, finite bounds/increment/current value, actual value delivery and notification, independent windows and invalid/disabled requests",
        "radio hierarchy, sibling indices, parent geometry, exclusive/idempotent selection and independent groups",
        "actual keyboard focus, focus states, keyboard activation and non-focusable rejection",
        "registry discovery",
        "single application/two windows",
        "UTF-8 roles",
        "positive window/screen extents",
        "real native press once per window",
        "disabled/reenabled state",
        "static text read only",
        "removed control/window invalidation",
        "bulk cache schema",
        "invalid RPC and read-only property rejection",
        "hit testing",
        "hidden window action rejection",
    ]
    raw_bus.close()
    process.stdin.write(b"q")
    process.stdin.flush()
    assert process.wait(timeout=10) == 0
    for setting in [
        dict(NO_AT_BRIDGE="1"),
        dict(NO_AT_BRIDGE="0", DBUS_SESSION_BUS_ADDRESS="unix:path=/nonexistent/physim-test-bus"),
    ]:
        fallback_env = dict(env, **setting)
        result = subprocess.run(
            [a.fixture, "--fallback"],
            input=b"q",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=fallback_env,
            timeout=15,
        )
        assert result.returncode == 0, (setting, result.stderr.decode())
    checks.append("normal rendered GUI with disabled or absent accessibility bus")
    pump()
    assert any(e["type"].startswith("object:children-changed") for e in events) and any(
        e["type"].startswith("object:state-changed") for e in events
    )
    assert any(
        e["type"].startswith("object:state-changed:checked") and e["detail1"] == 1 for e in events
    )
    assert any(
        e["type"].startswith("object:state-changed:checked") and e["detail1"] == 0 for e in events
    )
finally:
    if process.poll() is None:
        process.kill()
        process.wait()
    stdout.close()
    stderr.close()
    (a.work / "results.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "events": events,
                "discovery": discovery,
                "fixture_pid": process.pid,
                "exit_code": process.returncode,
                "late_document_blur_replay": a.late_document_blur,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
print(
    "Linux AT-SPI: independent registry discovery, two actual rendered windows, roles/UTF-8, coordinates, native actions, state/cache updates and safe unregister passed"
)
