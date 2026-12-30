"""Run against demo only, for example python tests/web/test_panel.py http://127.0.0.1:18080."""

import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"
report = Path(__file__).resolve().parents[2] / "reports"
report.mkdir(exist_ok=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1240, "height": 880})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(url, timeout=12000)

    def wait(condition):
        page.wait_for_function(condition, timeout=9000)

    def click(selector):
        page.locator(selector).click(timeout=3500)

    def scene(name):
        click("#scenario")
        click('[data-scene="' + name + '"]')

    page.wait_for_timeout(1100)
    print(page.evaluate("[state.profile,linked,socket.readyState,document.getElementById('reason').innerText]"))
    wait("state.profile==='demo' && !!state.status")
    if page.evaluate("state.status.latched"):
        scene("clear")
        wait("state.status.can_reset")
        click("#reset")
        wait("!state.status.latched")
    wait("state.route?.map_id==='hkuspace_10f' && state.route?.previews?.room1003?.length>2")
    assert page.locator(".dest").count() == 10
    page.screenshot(path=str(report / "panel.png"), full_page=True)
    click("#plus")
    click("#fit")
    click('.place[data-place="room1004"] .number')
    wait("selected==='room1004' && state.status.mode==='idle'")
    print("PASS campus map, preview, zoom, no dispatch on room selection")
    print(page.locator("body").inner_text()[:280])
    wait("state.profile==='demo' && state.status?.state==='ready'")
    click('[data-id="lift"]')
    click("#start")
    wait("state.wheels.v>.25")
    scene("person")
    wait("state.status.scale===.5 && state.wheels.v>0 && state.wheels.v<=.2")
    scene("drop")
    wait("state.status.latched && state.wheels.v===0 && state.wheels.w===0")
    assert page.locator("#reset").is_disabled()
    scene("clear")
    wait("state.status.can_reset && state.status.latched")
    click("#reset")
    wait("state.status.mode==='idle' && !state.status.latched && state.wheels.v===0")
    print("PASS station, person slowdown, left cliff, latched stop and reset to idle")
    page.set_viewport_size({"width": 390, "height": 840})
    page.screenshot(path=str(report / "phone.png"), full_page=True)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    click("#manual")
    pad = page.locator("#stick")
    pad.scroll_into_view_if_needed()
    rect = pad.bounding_box()
    page.mouse.move(rect["x"] + 0.32 * rect["width"], rect["y"] + 0.28 * rect["height"])
    page.mouse.down()
    wait("state.wheels.v>0 && state.wheels.w>0 && state.wheels.right>state.wheels.left")
    page.mouse.up()
    wait("state.wheels.v===0 && state.wheels.w===0")
    scene("lost")
    wait("state.ground.fault==='tof_right_lost' && state.status.scale===0")
    scene("clear")
    wait("state.status.state==='ready'")
    click("#stop")
    wait("state.status.latched && state.status.scale===0")
    print("PASS mobile width, joystick, release, ToF timeout and soft stop")
    click("#reset")
    wait("state.status.mode==='idle' && !state.status.latched")
    click("#auto")
    click('[data-id="lift"]')
    click("#start")
    wait("state.wheels.v>.1 || Math.abs(state.wheels.w)>.1")
    page.evaluate("socket.close()")
    page.wait_for_timeout(650)
    page.reload()
    wait("state.status?.latched && state.wheels?.v===0 && state.wheels?.w===0")
    print("PASS disconnect during station dispatch, latched zero on reconnect")
    click("#reset")
    wait("state.status.mode==='idle' && !state.status.latched")
    assert not errors, errors
    browser.close()
